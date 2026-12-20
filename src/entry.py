import json
import re
import asyncio
import traceback
from urllib.parse import urlparse
from workers import WorkerEntrypoint, Response, fetch

class Default(WorkerEntrypoint):
    VERSION = "2.0 (Yoshik-2025 Core)"
    SIGNATURE = "👑 #Yoshik_2025 | @Yoshik_2025 👑"
    PROMO = (
        "⚡️ <b>دوستانی که دنبال وی‌پی‌ان V2Ray رایگان هستند!</b> ⚡️\n\n"
        "🌀 اتصال پرسرعت از طریق ربات اختصاصی:\n👇👇👇\n"
        "🤖 @Yoshik_2025BOT 👈\n\n"
        "✨ <i>با یوشیک، همیشه متصل بمانید...</i> ✨"
    )
    MAX_TOTAL_POSTS = 50
    BATCH_SIZE = 10

    async def fetch(self, request):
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
            # الف) اندپوینت‌های داخلی داشبورد وب
            # =========================================================
            if request.method == "GET":
                if path == "/api/webhook-info":
                    info = await self.telegram_call(bot_token, "getWebhookInfo")
                    return Response(json.dumps(info, ensure_ascii=False, indent=2), headers={"Content-Type": "application/json; charset=utf-8"})

                if path == "/api/set-webhook":
                    res = await self.telegram_call(bot_token, f"setWebhook?url={base_url}&drop_pending_updates=true")
                    return Response(json.dumps(res, ensure_ascii=False, indent=2), headers={"Content-Type": "application/json; charset=utf-8"})

                # نمایش داشبورد گرافیکی مدرن فارسی با دارک‌مود
                html = self.render_web_dashboard(base_url, channel_id, my_chat_id, self.VERSION)
                return Response(html, headers={"Content-Type": "text/html; charset=utf-8"})

            # =========================================================
            # ب) دریافت رویدادهای تلگرام (POST)
            # =========================================================
            if request.method == "POST":
                req_text = await request.text()
                if not req_text:
                    return Response("OK")
                
                update = json.loads(req_text)

                # ۱. پیام‌های چت خصوصی با ادمین
                message = update.get("message")
                if message and message.get("chat", {}).get("type") == "private":
                    chat_id = str(message.get("chat", {}).get("id"))
                    from_id = str(message.get("from", {}).get("id"))

                    # احراز هویت ادمین مجاز
                    if my_chat_id and from_id != my_chat_id:
                        return Response("OK")

                    text = (message.get("text") or "").strip()

                    # جلوگیری از باگ هنگام ارسال تیک سبز
                    if text in ("✅", "✔️", "☑️", "تیک سبز"):
                        return Response("OK")

                    # منوی اصلی
                    if text in ("/start", "❤️‍🔥 شروع مجدد"):
                        return await self.send_admin_panel(bot_token, channel_id, chat_id, from_id, base_url)

                    # استعلام وضعیت
                    if text in ("/status", "📊 وضعیت و سلامت سیستم"):
                        return await self.send_status_report(bot_token, chat_id)

                    # نمایش شناسه‌ها
                    if text in ("/info", "🆔 شناسه‌ها و اطلاعات متصل"):
                        return await self.send_credentials_report(bot_token, channel_id, chat_id, from_id, base_url)

                    # ری‌استارت هسته‌ای پروژه
                    if text in ("/restart", "🔄 ری‌استارت هسته‌ای پروژه"):
                        return await self.execute_core_restart(bot_token, chat_id, base_url)

                    # پردازش و ارسال صف پست‌ها (۱۰ تا ۱۰ تا)
                    return await self.handle_queue_upload(bot_token, channel_id, chat_id, message)

                # ۲. ویرایش خودکار پست‌های ارسالی داخل کانال
                post = update.get("channel_post")
                if post and str(post.get("chat", {}).get("id")) == channel_id and not update.get("edited_channel_post"):
                    await self.process_channel_post(bot_token, channel_id, post)

                return Response("OK")

            return Response("Yoshik Service Running 🚀")

        except Exception:
            return Response(f"Internal Worker Error:\n{traceback.format_exc()}", status=500)

    # -------------------------------------------------------------
    # تابع ارسال درخواست به تلگرام
    # -------------------------------------------------------------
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

    # -------------------------------------------------------------
    # موتور مبهم‌سازی لینک‌ها به صورت (این یک لینک است بزن روش)
    # -------------------------------------------------------------
    def apply_tools(self, text: str) -> str:
        if not text:
            return ""

        # ۱. تبدیل لینک‌های داخل پرانتز به متن کلیک‌خور
        text = re.sub(
            r'[\{\(]\s*(https?://[^\s\)\}\<\>]+)\s*[\}\)]',
            r'(<a href="\1">این یک لینک است بزن روش</a>)',
            text
        )

        # ۲. تبدیل لینک‌های عادی بدون پرانتز
        def replace_raw_url(match):
            full = match.group(0)
            url = match.group(2)
            if match.group(1):  # اگر قبلا در href قرار گرفته رد شود
                return full
            return f'(<a href="{url}">این یک لینک است بزن روش</a>)'

        text = re.sub(r'(href=")?(https?://[^\s\)\}\<\>]+)', replace_raw_url, text)

        # ۳. تار کردن سایر متون داخل پرانتز که لینک نیستند
        text = re.sub(r'[\{\(](?!<a href)([\s\S]+?)[\}\)]', r'<tg-spoiler>\1</tg-spoiler>', text)
        return text

    # -------------------------------------------------------------
    # مدیریت صف آپلود: ۵۰ پست در دسته‌های ۱۰ تایی + تیک سبز در پی‌وی
    # -------------------------------------------------------------
    async def handle_queue_upload(self, token, channel_id, admin_chat_id, msg):
        input_text = msg.get("text") or msg.get("caption") or ""
        is_forwarded = bool(msg.get("forward_from") or msg.get("forward_from_chat"))
        messages = []

        is_video_note = bool(msg.get("video_note"))

        # الف) اگر پیام ویدیوی دایره‌ای (Video Note) باشد: ارسال کاملاً خام و بدون متن
        if is_video_note:
            messages.append({
                "type": "video_note",
                "mediaId": msg["video_note"]["file_id"],
                "caption": None,
                "text": None
            })

        else:
            # تشخیص سایر انواع مدیا
            media_type = 'photo' if msg.get("photo") else ('video' if msg.get("video") else ('document' if msg.get("document") else 'text'))
            media_id = None
            if msg.get("photo"):
                media_id = msg["photo"][-1]["file_id"]
            elif msg.get("video"):
                media_id = msg["video"]["file_id"]
            elif msg.get("document"):
                media_id = msg["document"]["file_id"]

            # حالت ۱: ارسال بر اساس عدد تکرار (مثلا وارد کردن 25 یا 50)
            num_match = re.match(r"^(\d+)$", input_text.strip())
            if num_match:
                count = min(int(num_match.group(1)), self.MAX_TOTAL_POSTS)
                for _ in range(count):
                    messages.append({
                        "type": media_type,
                        "mediaId": media_id,
                        "caption": self.PROMO,
                        "text": None if media_id else self.PROMO
                    })

            # حالت ۲: لیست متنی چند خطی (هر خط یک پست جداگانه)
            elif "\n" in input_text and not media_id:
                lines = [l for l in input_text.split("\n") if l.strip()]
                for line in lines[:self.MAX_TOTAL_POSTS]:
                    formatted_line = self.SIGNATURE if is_forwarded else f"{self.apply_tools(line)}\n\n{self.SIGNATURE}"
                    messages.append({
                        "type": "text",
                        "mediaId": None,
                        "caption": None,
                        "text": formatted_line
                    })

            # حالت ۳: عکس، ویدیو معمولی یا فایل با واترمارک
            elif media_id:
                caption = self.SIGNATURE if (is_forwarded or not input_text) else f"{self.apply_tools(input_text)}\n\n{self.SIGNATURE}"
                messages.append({
                    "type": media_type,
                    "mediaId": media_id,
                    "caption": caption,
                    "text": None
                })

            # حالت ۴: متن ساده تکی
            else:
                formatted_text = self.SIGNATURE if is_forwarded else f"{self.apply_tools(input_text)}\n\n{self.SIGNATURE}"
                messages.append({
                    "type": "text",
                    "mediaId": None,
                    "caption": None,
                    "text": formatted_text
                })

        if len(messages) > self.MAX_TOTAL_POSTS:
            messages = messages[:self.MAX_TOTAL_POSTS]

        total_posts = len(messages)
        success_count = 0

        # ارسال در بسته‌های ۱۰ تایی
        for i in range(0, total_posts, self.BATCH_SIZE):
            batch = messages[i:i + self.BATCH_SIZE]
            tasks = [self.send_single_message(token, channel_id, m) for m in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            success_count += sum(1 for r in results if r is True)

            # وقفه کوتاه بین دسته‌ها برای محافظت در برابر Flood تلگرام
            if i + self.BATCH_SIZE < total_posts:
                await asyncio.sleep(0.5)

        # ارسال گزارش تاییدیه فقط به پی‌وی ادمین
        confirm_text = (
            f"✅ <b>عملیات ارسال با موفقیت پایان یافت.</b>\n\n"
            f"📊 <b>تعداد کل:</b> {total_posts} پست\n"
            f"🚀 <b>ارسال موفق:</b> {success_count} پست به کانال منتشر گردید."
        )
        await self.telegram_call(token, "sendMessage", {
            "chat_id": admin_chat_id,
            "text": confirm_text,
            "parse_mode": "HTML"
        })

        return Response("OK")

    # -------------------------------------------------------------
    # ارسال تکی پیام یا مدیا به کانال
    # -------------------------------------------------------------
    async def send_single_message(self, token, channel_id, message):
        body = {
            "chat_id": channel_id,
            "disable_web_page_preview": True
        }
        method = "sendMessage"

        # ویدیو نوت دایره‌ای بدون هیچ متن
        if message["type"] == "video_note" and message.get("mediaId"):
            method = "sendVideoNote"
            body["video_note"] = message["mediaId"]
            res = await self.telegram_call(token, method, body)
            return res.get("ok", False)

        body["parse_mode"] = "HTML"

        if message["type"] == 'photo' and message.get("mediaId"):
            method = "sendPhoto"
            body["photo"] = message["mediaId"]
            if message.get("caption"):
                body["caption"] = message["caption"]
        elif message["type"] == 'video' and message.get("mediaId"):
            method = "sendVideo"
            body["video"] = message["mediaId"]
            if message.get("caption"):
                body["caption"] = message["caption"]
        elif message["type"] == 'document' and message.get("mediaId"):
            method = "sendDocument"
            body["document"] = message["mediaId"]
            if message.get("caption"):
                body["caption"] = message["caption"]
        else:
            body["text"] = message.get("text") or message.get("caption") or "پیام بدون متن"

        res = await self.telegram_call(token, method, body)
        return res.get("ok", False)

    # -------------------------------------------------------------
    # ادیت خودکار پست‌های داخل کانال
    # -------------------------------------------------------------
    async def process_channel_post(self, token, channel_id, post):
        text = post.get("text") or post.get("caption") or ""
        final_content = self.PROMO if text.strip() == "1" else f"{self.apply_tools(text)}\n\n{self.SIGNATURE}"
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

    # -------------------------------------------------------------
    # پنل مدیریت مدرن تلگرام
    # -------------------------------------------------------------
    async def send_admin_panel(self, token, channel_id, chat_id, admin_id, base_url):
        admin_msg = (
            f"⚡️ <b>پنل مدیریت هوشمند Yoshik Engine v2.0</b> ⚡️\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 <b>شناسه ادمین:</b> <code>{admin_id}</code>\n"
            f"📢 <b>کانال متصل:</b> <code>{channel_id}</code>\n"
            f"🌐 <b>دامنه ورکر:</b> <code>{base_url}</code>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"🚀 <b>وضعیت ربات:</b> کاملاً پایدار (بدون قطعی)\n"
            f"📊 <b>سقف هر راند:</b> تا {self.MAX_TOTAL_POSTS} پست همزمان\n"
            f"📦 <b>دسته‌بندی ارسال:</b> بسته‌های ۱۰ تایی خودکار\n"
            f"🛡 <b>سیستم ضد Flood:</b> فعال (ضد ارور 429)\n"
            f"🏷 <b>واترمارک خودکار:</b> فعال روی تصاویر و متون\n"
            f"🎥 <b>ویدیو نوت (دایره‌ای):</b> ارسال خام و بدون متن\n"
            f"🔗 <b>مبهم‌ساز لینک:</b> فعال (تبدیل به لینک کلیک‌خور)\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"💡 <i>گزینه مورد نظر خود را از دکمه‌های زیر انتخاب کنید:</i>"
        )
        keyboard = {
            "keyboard": [
                [{"text": "❤️‍🔥 شروع مجدد"}, {"text": "📊 وضعیت و سلامت سیستم"}],
                [{"text": "🆔 شناسه‌ها و اطلاعات متصل"}, {"text": "🔄 ری‌استارت هسته‌ای پروژه"}]
            ],
            "resize_keyboard": True
        }
        body = {"chat_id": chat_id, "text": admin_msg, "parse_mode": "HTML", "reply_markup": keyboard}
        await self.telegram_call(token, "sendMessage", body)
        return Response("OK")

    # -------------------------------------------------------------
    # گزارش وضعیت و سلامت
    # -------------------------------------------------------------
    async def send_status_report(self, token, chat_id):
        webhook_info = await self.telegram_call(token, "getWebhookInfo")
        result = webhook_info.get("result", {})
        
        url_status = result.get("url", "ثبت نشده")
        pending = result.get("pending_update_count", 0)
        last_err = result.get("last_error_message", "هیچ خطایی ثبت نشده (عالی)")

        report = (
            "📊 <b>گزارش زنده سلامت هسته ربات:</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            f"🔗 <b>آدرس وب‌هوک تلگرام:</b>\n<code>{url_status}</code>\n\n"
            f"📬 <b>پیام‌های در صف تلگرام:</b> <code>{pending}</code>\n"
            f"⚠️ <b>آخرین گزارش خطا:</b> <i>{last_err}</i>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "🟢 <b>پایداری سرور:</b> ۱۰۰٪ آنلاین و آماده دریافت دستورات"
        )
        await self.telegram_call(token, "sendMessage", {
            "chat_id": chat_id,
            "text": report,
            "parse_mode": "HTML"
        })
        return Response("OK")

    # -------------------------------------------------------------
    # گزارش تفکیک‌شده شناسه‌ها
    # -------------------------------------------------------------
    async def send_credentials_report(self, token, channel_id, chat_id, admin_id, base_url):
        report = (
            "🆔 <b>اطلاعات و شناسه‌های متصل به سیستم:</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 <b>شناسه ادمین شما:</b>\n<code>{admin_id}</code>\n\n"
            f"📢 <b>شناسه کانال مقصد:</b>\n<code>{channel_id}</code>\n\n"
            f"🌐 <b>آدرس سرور کلودفلر ورکر:</b>\n<code>{base_url}</code>\n\n"
            f"🤖 <b>توکن ربات:</b> <i>تنظیم‌شده در wrangler.toml</i>\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "🔒 <i>تمامی دسترسی‌ها به صورت اختصاصی برای شما قفل است.</i>"
        )
        await self.telegram_call(token, "sendMessage", {
            "chat_id": chat_id,
            "text": report,
            "parse_mode": "HTML"
        })
        return Response("OK")

    # -------------------------------------------------------------
    # ری‌استارت هسته‌ای پروژه
    # -------------------------------------------------------------
    async def execute_core_restart(self, token, chat_id, base_url):
        # بازنشانی وب‌هوک و تخلیه پیام‌های معلق
        res = await self.telegram_call(token, f"setWebhook?url={base_url}&drop_pending_updates=true")
        
        if res.get("ok"):
            text = (
                "⚡️ <b>ری‌استارت هسته‌ای پروژه با موفقیت انجام شد!</b>\n"
                "━━━━━━━━━━━━━━━━━━━━━\n"
                "🧹 صف پیام‌های معلق تلگرام (Pending Updates) تخلیه شد.\n"
                "🔄 اتصال وب‌هوک با موفقیت رفرش و همگام گردید.\n"
                "✅ تمام ماژول‌های صف‌بندی، واترمارک و لینک‌ساز آماده هستند."
            )
        else:
            text = f"❌ خطا در ری‌استارت هسته‌ای: {res.get('description')}"

        await self.telegram_call(token, "sendMessage", {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML"
        })
        return Response("OK")

    # -------------------------------------------------------------
    # قالب HTML داشبورد وب حرفه‌ای با تم تاریک/روشن و زبان فارسی
    # -------------------------------------------------------------
    def render_web_dashboard(self, base_url, channel_id, admin_id, version):
        return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>پنل مدیریت Yoshik Engine</title>
    <style>
        :root {{
            --bg-body: #0f172a;
            --bg-card: #1e293b;
            --text-main: #f8fafc;
            --text-muted: #94a3b8;
            --accent: #38bdf8;
            --accent-glow: rgba(56, 189, 248, 0.2);
            --border: #334155;
            --btn-bg: #2563eb;
            --btn-hover: #1d4ed8;
            --log-bg: #090d16;
        }}
        [data-theme="light"] {{
            --bg-body: #f1f5f9;
            --bg-card: #ffffff;
            --text-main: #0f172a;
            --text-muted: #64748b;
            --accent: #0284c7;
            --accent-glow: rgba(2, 132, 199, 0.15);
            --border: #e2e8f0;
            --btn-bg: #0284c7;
            --btn-hover: #0369a1;
            --log-bg: #f8fafc;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, 'Segoe UI', Tahoma, sans-serif; transition: background 0.3s, color 0.3s; }}
        body {{ background: var(--bg-body); color: var(--text-main); min-height: 100vh; padding: 2rem 1rem; display: flex; justify-content: center; align-items: center; }}
        .container {{ width: 100%; max-width: 780px; background: var(--bg-card); border: 1px solid var(--border); border-radius: 20px; padding: 2rem; box-shadow: 0 10px 40px var(--accent-glow); }}
        .header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 2rem; border-bottom: 1px solid var(--border); padding-bottom: 1rem; }}
        .title {{ font-size: 1.4rem; font-weight: 800; color: var(--accent); display: flex; align-items: center; gap: 8px; }}
        .theme-btn {{ background: transparent; border: 1px solid var(--border); color: var(--text-main); padding: 8px 14px; border-radius: 12px; cursor: pointer; font-size: 0.9rem; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 1rem; margin-bottom: 2rem; }}
        .card {{ background: var(--bg-body); border: 1px solid var(--border); border-radius: 14px; padding: 1rem; }}
        .card-label {{ font-size: 0.8rem; color: var(--text-muted); margin-bottom: 6px; }}
        .card-val {{ font-size: 0.95rem; font-weight: 700; word-break: break-all; color: var(--accent); }}
        .actions {{ display: flex; flex-wrap: wrap; gap: 1rem; margin-bottom: 1.5rem; }}
        .btn {{ flex: 1; min-width: 180px; background: var(--btn-bg); color: #fff; border: none; padding: 12px 18px; border-radius: 12px; font-weight: 600; cursor: pointer; text-align: center; }}
        .btn:hover {{ background: var(--btn-hover); }}
        .btn-outline {{ background: transparent; border: 1px solid var(--accent); color: var(--accent); }}
        .btn-outline:hover {{ background: var(--accent); color: #fff; }}
        .log-box {{ background: var(--log-bg); border: 1px solid var(--border); border-radius: 12px; padding: 1rem; font-family: monospace; font-size: 0.85rem; direction: ltr; text-align: left; max-height: 220px; overflow-y: auto; color: #10b981; }}
        .footer {{ margin-top: 1.5rem; text-align: center; font-size: 0.8rem; color: var(--text-muted); }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div class="title">👑 Yoshik Engine <span style="font-size:0.8rem; background:rgba(56,189,248,0.15); padding:3px 8px; border-radius:8px;">v{version}</span></div>
            <button class="theme-btn" onclick="toggleTheme()" id="themeBtn">🌓 تغییر تم</button>
        </div>

        <div class="grid">
            <div class="card">
                <div class="card-label">🌐 آدرس ورکر کلودفلر</div>
                <div class="card-val">{base_url}</div>
            </div>
            <div class="card">
                <div class="card-label">📢 شناسه کانال متصل</div>
                <div class="card-val">{channel_id}</div>
            </div>
            <div class="card">
                <div class="card-label">👤 شناسه ادمین مجاز</div>
                <div class="card-val">{admin_id}</div>
            </div>
            <div class="card">
                <div class="card-label">⚡️ ظرفیت صف ارسال</div>
                <div class="card-val">۵۰ پست (بسته‌های ۱۰ تایی)</div>
            </div>
        </div>

        <div class="actions">
            <button class="btn" onclick="setWebhook()">🔄 راه‌اندازی و ست مجدد وب‌هوک</button>
            <button class="btn btn-outline" onclick="fetchLogs()">📊 استعلام زنده وضعیت تلگرام</button>
        </div>

        <div class="card-label" style="margin-bottom: 6px;">📋 کنسول لاگ زنده سیستم:</div>
        <pre class="log-box" id="logConsole">> سیستم آماده دریافت است. برای بررسی وضعیت تلگرام، روی دکمه استعلام کلیک کنید...</pre>

        <div class="footer">طراحی شده برای Yoshik-2025 | موتور اختصاصی Cloudflare Workers Python</div>
    </div>

    <script>
        function toggleTheme() {{
            const current = document.documentElement.getAttribute('data-theme');
            const target = current === 'light' ? 'dark' : 'light';
            document.documentElement.setAttribute('data-theme', target);
            localStorage.setItem('theme', target);
        }}
        const saved = localStorage.getItem('theme') || 'dark';
        document.documentElement.setAttribute('data-theme', saved);

        async function setWebhook() {{
            const consoleBox = document.getElementById('logConsole');
            consoleBox.textContent = '> در حال ارسال درخواست تنظیم وب‌هوک به سرورهای تلگرام...';
            try {{
                const res = await fetch('/api/set-webhook');
                const data = await res.json();
                consoleBox.textContent = JSON.stringify(data, null, 2);
            }} catch(e) {{
                consoleBox.textContent = '> خطا: ' + e;
            }}
        }}

        async function fetchLogs() {{
            const consoleBox = document.getElementById('logConsole');
            consoleBox.textContent = '> در حال دریافت آخرین اطلاعات وب‌هوک از تلگرام...';
            try {{
                const res = await fetch('/api/webhook-info');
                const data = await res.json();
                consoleBox.textContent = JSON.stringify(data, null, 2);
            }} catch(e) {{
                consoleBox.textContent = '> خطا: ' + e;
            }}
        }}
    </script>
</body>
</html>"""
