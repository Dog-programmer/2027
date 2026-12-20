import json
import re
import time
import asyncio
import traceback
from urllib.parse import urlparse
from workers import WorkerEntrypoint, Response, fetch

# متغیرهای سراسری قفل سیستم در حین ارسال
IS_SYSTEM_LOCKED = False
LOCK_EXPIRATION_TIME = 0

class Default(WorkerEntrypoint):
    VERSION = "2.0 (Yoshik-2025 Core)"
    SIGNATURE = "👑 #Yoshik_2025 | @Yoshik_2025 👑"
    MAX_TOTAL_POSTS = 50
    BATCH_SIZE = 5            # بسته‌های ۵ تایی
    BATCH_PAUSE_SECONDS = 5.0 # مکث دقیق ۵ ثانیه‌ای بین بسته‌ها
    MESSAGE_INTERVAL = 0.3    # فاصله یکنواخت بین پیام‌ها برای عدم توقف در ۵ تای آخر

    # پروتکل‌های وی‌پی‌ان برای تفکیک لیست کانفیگ از مقاله طولانی
    CONFIG_PROTOCOLS = (
        "vless://", "vmess://", "trojan://", "ss://", 
        "ssr://", "tuic://", "hy2://", "hysteria2://", 
        "wireguard://", "wg://"
    )

    async def fetch(self, request):
        global IS_SYSTEM_LOCKED, LOCK_EXPIRATION_TIME
        try:
            bot_token = getattr(self.env, "BOT_TOKEN", None)
            channel_id = str(getattr(self.env, "CHANNEL_ID", "")).replace("ID:", "").strip()
            my_chat_id = str(getattr(self.env, "MY_CHAT_ID", "")).strip() if getattr(self.env, "MY_CHAT_ID", None) else None

            if not bot_token:
                return Response("❌ متغیر BOT_TOKEN در فایل wrangler.toml یافت نشد!", status=500)

            parsed_url = urlparse(request.url)
            base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
            path = parsed_url.path

            # =========================================================
            # ۱. داشبورد وب
            # =========================================================
            if request.method == "GET":
                if path == "/api/webhook-info":
                    info = await self.telegram_call(bot_token, "getWebhookInfo")
                    return Response(json.dumps(info, ensure_ascii=False, indent=2), headers={"Content-Type": "application/json; charset=utf-8"})

                if path == "/api/set-webhook":
                    res = await self.telegram_call(bot_token, f"setWebhook?url={base_url}&drop_pending_updates=true")
                    return Response(json.dumps(res, ensure_ascii=False, indent=2), headers={"Content-Type": "application/json; charset=utf-8"})

                html = self.render_web_dashboard(base_url, channel_id, my_chat_id, self.VERSION)
                return Response(html, headers={"Content-Type": "text/html; charset=utf-8"})

            # =========================================================
            # ۲. دریافت رویدادهای تلگرام (POST)
            # =========================================================
            if request.method == "POST":
                req_text = await request.text()
                if not req_text:
                    return Response("OK")
                
                update = json.loads(req_text)

                message = update.get("message")
                if message and message.get("chat", {}).get("type") == "private":
                    chat_id = str(message.get("chat", {}).get("id"))
                    from_id = str(message.get("from", {}).get("id"))

                    if my_chat_id and from_id != my_chat_id and chat_id != my_chat_id:
                        return Response("OK")

                    text = (message.get("text") or "").strip()

                    # پیشگیری از باگ تیک سبز
                    if text in ("✅", "✔️", "☑️", "تیک سبز"):
                        return Response("OK")

                    # بررسی قفل فعال: اگر ارسالی در جریان باشد هیچ دستوری اجرا نمی‌شود
                    now = time.time()
                    if IS_SYSTEM_LOCKED and now < LOCK_EXPIRATION_TIME:
                        lock_notice = (
                            "🔒 <b>سیستم در حال حاضر قفل است!</b>\n\n"
                            "⏳ صف ارسال پست‌ها به کانال در حال پردازش می‌باشد.\n"
                            "⚠️ جهت جلوگیری از تداخل و مسدود شدن توسط تلگرام، تمام دستورات تا پایان کامل ارسال متوقف هستند.\n\n"
                            "<i>لطفاً تا دریافت پیام تایید نهایی صبور باشید...</i>"
                        )
                        await self.telegram_call(bot_token, "sendMessage", {
                            "chat_id": chat_id,
                            "text": lock_notice,
                            "parse_mode": "HTML"
                        })
                        return Response("OK")

                    # منوی اصلی و استارت
                    if text.startswith("/start") or text in ("❤️‍🔥 شروع مجدد", "/restart", "شروع مجدد", "منو"):
                        return await self.send_admin_panel(bot_token, channel_id, chat_id, from_id, base_url)

                    if text in ("/status", "📊 وضعیت و سلامت سیستم"):
                        return await self.send_status_report(bot_token, chat_id)

                    if text in ("/info", "🆔 شناسه‌ها و اطلاعات متصل"):
                        return await self.send_credentials_report(bot_token, channel_id, chat_id, from_id, base_url)

                    # پردازش و ارسال صف با سیستم قفل کامل
                    return await self.handle_queue_upload(bot_token, channel_id, chat_id, message)

                # ادیت خودکار پست در کانال با رعایت سقف طول متن
                post = update.get("channel_post")
                if post and str(post.get("chat", {}).get("id")) == channel_id and not update.get("edited_channel_post"):
                    await self.process_channel_post(bot_token, channel_id, post)

                return Response("OK")

            return Response("Yoshik Service Running 🚀")

        except Exception:
            return Response(f"Internal Worker Error:\n{traceback.format_exc()}", status=500)

    async def telegram_call(self, token, method_or_query, payload=None):
        url = f"https://api.telegram.org/bot{token}/{method_or_query}"
        try:
            if payload is not None:
                res = await fetch(
                    url,
                    method="POST",
                    headers={"Content-Type": "application/json"},
                    body=json.dumps(payload)
                )
            else:
                res = await fetch(url)

            text = await res.text()
            return json.loads(text)
        except Exception as e:
            return {"ok": False, "description": str(e)}

    # سیستم مبهم‌ساز لینک بدون پرانتز
    def apply_tools(self, text: str) -> str:
        if not text:
            return ""

        text = re.sub(r'[\{\(]\s*(https?://[^\s\)\}\<\>]+)\s*[\}\)]', r'\1', text)

        def replace_url(match):
            full = match.group(0)
            url = match.group(2)
            if match.group(1):
                return full
            return f'<a href="{url}">این یک لینک است بزن روش</a>'

        text = re.sub(r'(href=")?(https?://[^\s\)\}\<\>]+)', replace_url, text)
        text = re.sub(r'[\{\(](?!<a href)([\s\S]+?)[\}\)]', r'<tg-spoiler>\1</tg-spoiler>', text)
        return text

    # فرمت متن با در نظر گرفتن سقف کاراکتر تلگرام (۴۰۹۶ متن / ۱۰۲۴ مدیا)
    def prepare_final_text(self, text: str, is_caption=False) -> str:
        max_limit = 1024 if is_caption else 4096
        formatted = self.apply_tools(text)
        signature_block = f"\n\n{self.SIGNATURE}"
        
        allowed_len = max_limit - len(signature_block)
        if len(formatted) > allowed_len:
            formatted = formatted[:allowed_len - 3] + "..."
            
        return f"{formatted}{signature_block}"

    async def handle_queue_upload(self, token, channel_id, admin_chat_id, msg):
        global IS_SYSTEM_LOCKED, LOCK_EXPIRATION_TIME
        
        input_text = msg.get("text") or msg.get("caption") or ""
        is_forwarded = bool(msg.get("forward_from") or msg.get("forward_from_chat"))
        messages = []

        is_video_note = bool(msg.get("video_note"))

        # ویدیوی دایره‌ای (ارسال کاملاً خام)
        if is_video_note:
            messages.append({
                "type": "video_note",
                "mediaId": msg["video_note"]["file_id"],
                "caption": None,
                "text": None
            })
        else:
            media_type = 'photo' if msg.get("photo") else ('video' if msg.get("video") else ('document' if msg.get("document") else 'text'))
            media_id = None
            if msg.get("photo"):
                media_id = msg["photo"][-1]["file_id"]
            elif msg.get("video"):
                media_id = msg["video"]["file_id"]
            elif msg.get("document"):
                media_id = msg["document"]["file_id"]

            # ۱. عدد تکرار
            num_match = re.match(r"^(\d+)$", input_text.strip())
            if num_match:
                count = int(num_match.group(1))
                if count > self.MAX_TOTAL_POSTS:
                    err_msg = (
                        f"⚠️ <b>خطا در ارسال:</b> سقف مجاز حداکثر ۵۰ پست است!\n\n"
                        f"شما درخواست ارسال <b>{count}</b> پست داده‌اید. لطفاً عددی بین ۱ تا ۵۰ ارسال کنید."
                    )
                    await self.telegram_call(token, "sendMessage", {"chat_id": admin_chat_id, "text": err_msg, "parse_mode": "HTML"})
                    return Response("OK")

                for _ in range(count):
                    messages.append({
                        "type": media_type,
                        "mediaId": media_id,
                        "caption": self.SIGNATURE,
                        "text": None if media_id else self.SIGNATURE
                    })

            # ۲. بررسی آیا متن لیست کانفیگ است یا مقاله طولانی یکپارچه
            elif "\n" in input_text and not media_id:
                lines = [l for l in input_text.split("\n") if l.strip()]
                # تشخیص لیست کانفیگ
                is_config_list = any(l.strip().lower().startswith(self.CONFIG_PROTOCOLS) for l in lines)

                if is_config_list:
                    if len(lines) > self.MAX_TOTAL_POSTS:
                        err_msg = (
                            f"⚠️ <b>خطا در ارسال:</b> تعداد کانفیگ‌های ارسالی ({len(lines)} خط) بیشتر از سقف مجاز (۵۰ خط) است.\n\n"
                            f"لطفاً تعداد را به ۵۰ یا کمتر کاهش دهید."
                        )
                        await self.telegram_call(token, "sendMessage", {"chat_id": admin_chat_id, "text": err_msg, "parse_mode": "HTML"})
                        return Response("OK")

                    for line in lines:
                        formatted_line = self.SIGNATURE if is_forwarded else self.prepare_final_text(line, is_caption=False)
                        messages.append({
                            "type": "text",
                            "mediaId": None,
                            "caption": None,
                            "text": formatted_line
                        })
                else:
                    # مقاله یا متن طولانی چند پاراگرافی (در قالب یک پست کامل)
                    final_article = self.SIGNATURE if is_forwarded else self.prepare_final_text(input_text, is_caption=False)
                    messages.append({
                        "type": "text",
                        "mediaId": None,
                        "caption": None,
                        "text": final_article
                    })

            # ۳. مدیا با کپشن طولانی
            elif media_id:
                caption = self.SIGNATURE if (is_forwarded or not input_text) else self.prepare_final_text(input_text, is_caption=True)
                messages.append({
                    "type": media_type,
                    "mediaId": media_id,
                    "caption": caption,
                    "text": None
                })

            # ۴. متن تکی معمولی
            else:
                formatted_text = self.SIGNATURE if is_forwarded else self.prepare_final_text(input_text, is_caption=False)
                messages.append({
                    "type": "text",
                    "mediaId": None,
                    "caption": None,
                    "text": formatted_text
                })

        total_posts = len(messages)
        success_count = 0

        # اگر بیش از ۱ پیام باشد، قفل را فعال می‌کنیم
        if total_posts > 1:
            IS_SYSTEM_LOCKED = True
            LOCK_EXPIRATION_TIME = time.time() + 90  # حداکثر ۹۰ ثانیه زمان انقضای امنیتی

        try:
            # تقسیم به بسته‌های دقیقاً ۵ تایی
            batches = [messages[i:i + self.BATCH_SIZE] for i in range(0, total_posts, self.BATCH_SIZE)]

            for b_index, batch in enumerate(batches):
                for m in batch:
                    ok = await self.send_message_with_smart_retry(token, channel_id, m)
                    if ok:
                        success_count += 1
                    # فاصله یکنواخت ۰.۳ ثانیه‌ای
                    await asyncio.sleep(self.MESSAGE_INTERVAL)

                # مکث دقیق ۵ ثانیه‌ای بین بسته‌ها
                if b_index < len(batches) - 1:
                    await asyncio.sleep(self.BATCH_PAUSE_SECONDS)

            # ارسال پیام تایید در پایان
            if total_posts > 1:
                report = (
                    f"✅ <b>عملیات ارسال به کانال به پایان رسید.</b>\n\n"
                    f"📊 <b>تعداد کل:</b> {total_posts} پست\n"
                    f"🚀 <b>ارسال موفق:</b> {success_count} پست در بسته‌های ۵ تایی با مکث ۵ ثانیه منتشر گردید.\n\n"
                    f"🔓 <i>قفل سیستم باز شد؛ اکنون می‌توانید دستورات جدید ارسال کنید.</i>"
                )
                await self.telegram_call(token, "sendMessage", {"chat_id": admin_chat_id, "text": report, "parse_mode": "HTML"})

        finally:
            # آزادسازی قفل در هر شرایطی
            IS_SYSTEM_LOCKED = False
            LOCK_EXPIRATION_TIME = 0

        return Response("OK")

    async def send_message_with_smart_retry(self, token, channel_id, message):
        for attempt in range(3):
            body = {
                "chat_id": channel_id,
                "disable_web_page_preview": True
            }
            method = "sendMessage"

            if message["type"] == "video_note" and message.get("mediaId"):
                method = "sendVideoNote"
                body["video_note"] = message["mediaId"]
            else:
                body["parse_mode"] = "HTML"
                if message["type"] == 'photo' and message.get("mediaId"):
                    method = "sendPhoto"
                    body["photo"] = message["mediaId"]
                    if message.get("caption"): body["caption"] = message["caption"]
                elif message["type"] == 'video' and message.get("mediaId"):
                    method = "sendVideo"
                    body["video"] = message["mediaId"]
                    if message.get("caption"): body["caption"] = message["caption"]
                elif message["type"] == 'document' and message.get("mediaId"):
                    method = "sendDocument"
                    body["document"] = message["mediaId"]
                    if message.get("caption"): body["caption"] = message["caption"]
                else:
                    body["text"] = message.get("text") or message.get("caption") or "پیام بدون متن"

            res = await self.telegram_call(token, method, body)

            if res.get("ok"):
                return True

            err_desc = res.get("description", "").lower()
            if "retry after" in err_desc:
                match = re.search(r'retry after (\d+)', err_desc)
                wait_sec = int(match.group(1)) if match else 5
                await asyncio.sleep(min(wait_sec, 6))
            else:
                break

        return False

    async def process_channel_post(self, token, channel_id, post):
        text = post.get("text") or post.get("caption") or ""
        is_caption = post.get("caption") is not None
        final_content = self.prepare_final_text(text, is_caption=is_caption)
        is_text = "text" in post and post["text"] is not None
        method = "editMessageText" if is_text else "editMessageCaption"

        body = {
            "chat_id": channel_id,
            "message_id": post.get("message_id"),
            ("text" if is_text else "caption"): final_content,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        await self.telegram_call(token, method, body)

    async def send_admin_panel(self, token, channel_id, chat_id, admin_id, base_url):
        admin_msg = (
            f"⚡️ <b>پنل مدیریت هوشمند Yoshik Engine v2.0</b> ⚡️\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 <b>شناسه ادمین:</b> <code>{admin_id}</code>\n"
            f"📢 <b>کانال متصل:</b> <code>{channel_id}</code>\n"
            f"🌐 <b>دامنه ورکر:</b> <code>{base_url}</code>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"🚀 <b>وضعیت ربات:</b> کاملاً پایدار (دارای قفل هوشمند)\n"
            f"📊 <b>سقف هر راند:</b> تا {self.MAX_TOTAL_POSTS} پست همزمان\n"
            f"⏱ <b>الگوریتم ارسال:</b> بسته‌های ۵ تایی با مکث ۵ ثانیه\n"
            f"🏷 <b>امضای خودکار:</b> فعال روی تمام پست‌ها و مقالات\n"
            f"🎥 <b>ویدیو نوت:</b> ارسال خام و بدون متن\n"
            f"🔗 <b>مبهم‌ساز لینک:</b> فعال (متن کلیک‌خور بدون پرانتز)\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"💡 <i>گزینه مورد نظر خود را انتخاب کنید:</i>"
        )
        keyboard = {
            "keyboard": [
                [{"text": "❤️‍🔥 شروع مجدد"}, {"text": "📊 وضعیت و سلامت سیستم"}],
                [{"text": "🆔 شناسه‌ها و اطلاعات متصل"}]
            ],
            "resize_keyboard": True
        }
        body = {"chat_id": chat_id, "text": admin_msg, "parse_mode": "HTML", "reply_markup": keyboard}
        res = await self.telegram_call(token, "sendMessage", body)
        if not res.get("ok"):
            body.pop("parse_mode", None)
            await self.telegram_call(token, "sendMessage", body)

        return Response("OK")

    async def send_status_report(self, token, chat_id):
        webhook_info = await self.telegram_call(token, "getWebhookInfo")
        result = webhook_info.get("result", {})
        
        url_status = result.get("url", "ثبت نشده")
        pending = result.get("pending_update_count", 0)
        last_err = result.get("last_error_message", "هیچ خطایی ثبت نشده (عالی)")

        report = (
            "📊 <b>گزارش زنده سلامت هسته ربات:</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            f"🔗 <b>آدرس وب‌هوک:</b>\n<code>{url_status}</code>\n\n"
            f"📬 <b>پیام‌های در صف:</b> <code>{pending}</code>\n"
            f"⚠️ <b>وضعیت خطا:</b> <i>{last_err}</i>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "🟢 <b>پایداری سرور:</b> ۱۰۰٪ آنلاین و آماده پردازش"
        )
        await self.telegram_call(token, "sendMessage", {"chat_id": chat_id, "text": report, "parse_mode": "HTML"})
        return Response("OK")

    async def send_credentials_report(self, token, channel_id, chat_id, admin_id, base_url):
        report = (
            "🆔 <b>اطلاعات و شناسه‌های متصل به سیستم:</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 <b>شناسه ادمین:</b> <code>{admin_id}</code>\n\n"
            f"📢 <b>شناسه کانال مقصد:</b> <code>{channel_id}</code>\n\n"
            f"🌐 <b>آدرس ورکر کلودفلر:</b>\n<code>{base_url}</code>\n\n"
            f"🤖 <b>توکن ربات:</b> <i>تنظیم‌شده در wrangler.toml</i>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "🔒 <i>دسترسی‌ها اختصاصی برای شما محافظت شده است.</i>"
        )
        await self.telegram_call(token, "sendMessage", {"chat_id": chat_id, "text": report, "parse_mode": "HTML"})
        return Response("OK")

    def render_web_dashboard(self, base_url, channel_id, admin_id, version):
        return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl" data-theme="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>داشبورد مدیریتی Yoshik v{version}</title>
    <style>
        :root {{
            --bg: #070b14;
            --card-bg: #0f172a;
            --card-inner: #162036;
            --text-main: #f1f5f9;
            --text-muted: #8e9db5;
            --accent: #38bdf8;
            --border: #1e293b;
            --btn-primary: #0284c7;
            --btn-hover: #0369a1;
            --console-bg: #030712;
        }}
        [data-theme="light"] {{
            --bg: #f8fafc;
            --card-bg: #ffffff;
            --card-inner: #f1f5f9;
            --text-main: #0f172a;
            --text-muted: #64748b;
            --accent: #0284c7;
            --border: #cbd5e1;
            --btn-primary: #0284c7;
            --btn-hover: #0369a1;
            --console-bg: #1e293b;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Tahoma, sans-serif; }}
        body {{ background: var(--bg); color: var(--text-main); min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 1.5rem; }}
        .dashboard {{ width: 100%; max-width: 820px; background: var(--card-bg); border: 1px solid var(--border); border-radius: 20px; padding: 2rem; box-shadow: 0 10px 40px rgba(0,0,0,0.4); }}
        .top-bar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.8rem; border-bottom: 1px solid var(--border); padding-bottom: 1rem; }}
        .brand {{ font-size: 1.3rem; font-weight: 800; color: var(--accent); }}
        .theme-toggle {{ background: var(--card-inner); border: 1px solid var(--border); color: var(--text-main); padding: 8px 14px; border-radius: 12px; cursor: pointer; font-size: 0.85rem; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 1rem; margin-bottom: 1.8rem; }}
        .card {{ background: var(--card-inner); border: 1px solid var(--border); border-radius: 14px; padding: 1rem; }}
        .label {{ font-size: 0.8rem; color: var(--text-muted); margin-bottom: 4px; }}
        .value {{ font-size: 0.95rem; font-weight: 700; color: var(--accent); word-break: break-all; }}
        .buttons {{ display: flex; flex-wrap: wrap; gap: 1rem; margin-bottom: 1.5rem; }}
        .btn {{ flex: 1; min-width: 200px; padding: 12px 18px; border-radius: 12px; border: none; font-weight: 700; cursor: pointer; text-align: center; font-size: 0.9rem; }}
        .btn-blue {{ background: var(--btn-primary); color: #fff; }}
        .btn-blue:hover {{ background: var(--btn-hover); }}
        .btn-outline {{ background: transparent; border: 1px solid var(--border); color: var(--text-main); }}
        .btn-outline:hover {{ background: var(--card-inner); border-color: var(--accent); }}
        .console-wrap {{ position: relative; }}
        .console {{ background: var(--console-bg); border: 1px solid var(--border); border-radius: 14px; padding: 1.2rem; font-family: 'Courier New', monospace; font-size: 0.85rem; color: #a5f3fc; direction: ltr; text-align: left; max-height: 240px; overflow-y: auto; white-space: pre-wrap; }}
        .footer {{ margin-top: 1.5rem; text-align: center; font-size: 0.78rem; color: var(--text-muted); }}
    </style>
</head>
<body>
    <div class="dashboard">
        <div class="top-bar">
            <div class="brand">👑 Yoshik Engine <span style="font-size:0.75rem; background:rgba(56,189,248,0.15); padding:3px 8px; border-radius:8px;">v{version}</span></div>
            <button class="theme-toggle" onclick="toggleTheme()" id="themeBtn">🌓 تغییر حالت تم</button>
        </div>

        <div class="grid">
            <div class="card">
                <div class="label">🌐 آدرس ورکر کلودفلر</div>
                <div class="value">{base_url}</div>
            </div>
            <div class="card">
                <div class="label">📢 شناسه کانال متصل</div>
                <div class="value">{channel_id}</div>
            </div>
            <div class="card">
                <div class="label">👤 شناسه ادمین مجاز</div>
                <div class="value">{admin_id}</div>
            </div>
            <div class="card">
                <div class="label">⚡️ ساختار صف ارسال</div>
                <div class="value">بسته‌های ۵ تایی (مکث ۵ ثانیه)</div>
            </div>
        </div>

        <div class="buttons">
            <button class="btn btn-blue" onclick="setWebhook()">🔄 راه‌اندازی و ست مجدد وب‌هوک</button>
            <button class="btn btn-outline" onclick="fetchLogs()">📊 استعلام زنده لاگ تلگرام (JSON)</button>
        </div>

        <div class="label" style="margin-bottom: 6px;">📋 خروجی زنده لاگ و وضعیت تلگرام (JSON Output):</div>
        <div class="console-wrap">
            <pre class="console" id="logBox">// سیستم فعال است. برای مشاهده وضعیت روی دکمه استعلام کلیک کنید...</pre>
        </div>

        <div class="footer">Cloudflare Workers Python Runtime | Yoshik-2025 Core Engine</div>
    </div>

    <script>
        function toggleTheme() {{
            const cur = document.documentElement.getAttribute('data-theme');
            const target = cur === 'dark' ? 'light' : 'dark';
            document.documentElement.setAttribute('data-theme', target);
            localStorage.setItem('yoshik_theme', target);
        }}
        const savedTheme = localStorage.getItem('yoshik_theme') || 'dark';
        document.documentElement.setAttribute('data-theme', savedTheme);

        async function setWebhook() {{
            const box = document.getElementById('logBox');
            box.textContent = '> در حال ارتباط با تلگرام و تنظیم مجدد وب‌هوک...';
            try {{
                const res = await fetch('/api/set-webhook');
                const data = await res.json();
                box.textContent = JSON.stringify(data, null, 2);
            }} catch(e) {{
                box.textContent = JSON.stringify({{"error": String(e)}}, null, 2);
            }}
        }}

        async function fetchLogs() {{
            const box = document.getElementById('logBox');
            box.textContent = '> در حال دریافت وضعیت زنده از سرورهای تلگرام...';
            try {{
                const res = await fetch('/api/webhook-info');
                const data = await res.json();
                box.textContent = JSON.stringify(data, null, 2);
            }} catch(e) {{
                box.textContent = JSON.stringify({{"error": String(e)}}, null, 2);
            }}
        }}
    </script>
</body>
</html>"""
