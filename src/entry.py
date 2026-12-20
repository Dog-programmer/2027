import json
import re
import asyncio
import traceback
from urllib.parse import urlparse
from workers import WorkerEntrypoint, Response, fetch

class Default(WorkerEntrypoint):
    SIGNATURE = "👑 #Yoshik_2025 | @Yoshik_2025 👑"
    PROMO = (
        "⚡️ <b>دوستانی که دنبال وی‌پی‌ان V2Ray رایگان هستند!</b> ⚡️\n\n"
        "🌀 اتصال پرسرعت از طریق ربات اختصاصی:\n👇👇👇\n"
        "🤖 @Yoshik_2025BOT 👈\n\n"
        "✨ <i>با یوشیک، همیشه متصل بمانید...</i> ✨"
    )
    # سقف امن برای ارسال همزمان (سازگار با محدودیت ۵۰ تایی کلودفلر و ضد Flood تلگرام)
    MAX_TOTAL_POSTS = 40

    async def fetch(self, request):
        try:
            bot_token = getattr(self.env, "BOT_TOKEN", None)
            channel_id = str(getattr(self.env, "CHANNEL_ID", "")).replace("ID:", "").strip()
            my_chat_id = str(getattr(self.env, "MY_CHAT_ID", "")).strip() if getattr(self.env, "MY_CHAT_ID", None) else None

            if not bot_token:
                return Response("❌ متغیر BOT_TOKEN در فایل wrangler.toml یافت نشد!")

            parsed_url = urlparse(request.url)
            base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"

            # ۱. درخواست GET: ری‌استارت، بررسی سلامت و تنظیم وب‌هوک
            if request.method == "GET":
                res_data = await self.telegram_call(bot_token, f"setWebhook?url={base_url}&drop_pending_updates=false")

                if res_data.get("ok"):
                    if my_chat_id:
                        msg = (
                            "🔄 <b>سرویس یوشیک مجدداً راه‌اندازی و بررسی شد!</b>\n\n"
                            f"🌐 <b>آدرس متصل:</b> <code>{base_url}</code>\n"
                            "✅ ارتباط وب‌هوک با سرورهای تلگرام ۱۰۰٪ پایدار است."
                        )
                        await self.telegram_call(bot_token, "sendMessage", {
                            "chat_id": my_chat_id,
                            "text": msg,
                            "parse_mode": "HTML"
                        })

                    return Response(
                        f"✅ ربات فعال و وب‌هوک متصل است!\n"
                        f"دامنه فعال: {base_url}\n"
                        f"کانال مقصد: {channel_id}"
                    )
                else:
                    return Response(f"❌ خطای تلگرام در وب‌هوک: {res_data.get('description')}")

            # ۲. دریافت رویدادهای تلگرام (POST)
            if request.method == "POST":
                req_text = await request.text()
                if not req_text:
                    return Response("OK")
                
                update = json.loads(req_text)

                # مدیریت چت خصوصی
                message = update.get("message")
                if message and message.get("chat", {}).get("type") == "private":
                    chat_id = str(message.get("chat", {}).get("id"))
                    from_id = str(message.get("from", {}).get("id"))

                    # دسترسی فقط برای ادمین تعیین شده
                    if my_chat_id and from_id != my_chat_id:
                        return Response("OK")

                    text = (message.get("text") or "").strip()

                    # دستورات وضعیت و ری‌استارت
                    if text in ("/start", "❤️‍🔥 شروع مجدد"):
                        return await self.send_admin_panel(bot_token, channel_id, chat_id, from_id, self.MAX_TOTAL_POSTS)

                    if text in ("/status", "/restart", "وضعیت"):
                        return await self.send_status_report(bot_token, channel_id, chat_id)

                    # ارسال پیام یا مدیا به کانال با صف هوشمند
                    return await self.handle_queue_upload(bot_token, channel_id, message, self.SIGNATURE, self.PROMO, self.MAX_TOTAL_POSTS)

                # مدیریت ادیت خودکار پست در کانال
                post = update.get("channel_post")
                if post and str(post.get("chat", {}).get("id")) == channel_id and not update.get("edited_channel_post"):
                    await self.process_channel_post(bot_token, channel_id, post, self.SIGNATURE, self.PROMO)

                return Response("OK")

            return Response("Yoshik Service Running 🚀")

        except Exception as e:
            return Response(f"Worker Error:\n{traceback.format_exc()}")

    # متد ارسال درخواست به API تلگرام با پایداری کامل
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

    # سیستم مبهم‌سازی لینک و اعمال اسپویلر
    def apply_tools(self, text: str) -> str:
        if not text:
            return ""
        # ۱. لینک‌هایی که داخل پرانتز یا آکولاد هستند به صورت اسپویلر پنهان شوند
        text = re.sub(
            r'[\{\(](https?://[^\s\)\}\<\>]+)[\}\)]',
            r'<tg-spoiler><a href="\1">🔗 مشاهده لینک</a></tg-spoiler>',
            text
        )
        # ۲. متن‌های عادی داخل پرانتز یا آکولاد تار (اسپویلر) شوند
        text = re.sub(
            r'[\{\(](?!<a href)([\s\S]+?)[\}\)]',
            r'<tg-spoiler>\1</tg-spoiler>',
            text
        )
        # ۳. لینک‌های باز و معمولی بدون اسپویلر به لینک تمیز تبدیل شوند
        text = re.sub(
            r'(?<!href=")(?<!">)(https?://[^\s\)\}\<\>]+)',
            r'<a href="\1">\1</a>',
            text
        )
        return text

    # مدیریت صف آپلود و انتشار رگباری بدون بلاک شدن
    async def handle_queue_upload(self, token, channel_id, msg, signature, promo, max_total):
        input_text = msg.get("text") or msg.get("caption") or ""
        is_forwarded = bool(msg.get("forward_from") or msg.get("forward_from_chat"))
        messages = []

        # استخراج فایل‌های چندرسانه‌ای
        media_type = 'photo' if msg.get("photo") else ('video' if msg.get("video") else ('document' if msg.get("document") else 'text'))
        media_id = None
        if msg.get("photo"):
            media_id = msg["photo"][-1]["file_id"]
        elif msg.get("video"):
            media_id = msg["video"]["file_id"]
        elif msg.get("document"):
            media_id = msg["document"]["file_id"]

        # حالت ۱: ارسال بر اساس عدد تکرار (مثلا وارد کردن ۲۰ یا ۳۵)
        num_match = re.match(r"^(\d+)$", input_text.strip())
        if num_match:
            count = min(int(num_match.group(1)), max_total)
            for _ in range(count):
                messages.append({
                    "type": media_type,
                    "mediaId": media_id,
                    "caption": promo,
                    "text": None if media_id else promo
                })

        # حالت ۲: متن چند خطی (تبدیل هر خط به یک پست مجزا)
        elif "\n" in input_text and not media_id:
            lines = [l for l in input_text.split("\n") if l.strip()]
            for line in lines[:max_total]:
                formatted_line = signature if is_forwarded else f"{self.apply_tools(line)}\n\n{signature}"
                messages.append({
                    "type": "text",
                    "mediaId": None,
                    "caption": None,
                    "text": formatted_line
                })

        # حالت ۳: تصویر یا ویدیو با واترمارک اختصاصی
        elif media_id:
            # اگر متنی همراه عکس/ویدیو بود، با فرمت و واترمارک فرستاده شود، در غیر اینصورت فقط واترمارک
            caption = signature if (is_forwarded or not input_text) else f"{self.apply_tools(input_text)}\n\n{signature}"
            messages.append({
                "type": media_type,
                "mediaId": media_id,
                "caption": caption,
                "text": None
            })

        # حالت ۴: متن ساده تکی
        else:
            formatted_text = signature if is_forwarded else f"{self.apply_tools(input_text)}\n\n{signature}"
            messages.append({
                "type": "text",
                "mediaId": None,
                "caption": None,
                "text": formatted_text
            })

        if len(messages) > max_total:
            messages = messages[:max_total]

        # ارسال کنترل‌شده برای جلوگیری از ارور ۴۲۹ تلگرام (Flood Wait)
        for m in messages:
            await self.send_single_message(token, channel_id, m)
            # یک وقفه بسیار کوتاه (۵۰ میلی‌ثانیه) تا سرور تلگرام به فرستادن رگباری حساس نشود
            if len(messages) > 1:
                await asyncio.sleep(0.05)

        return Response("OK")

    async def send_single_message(self, token, channel_id, message):
        body = {
            "chat_id": channel_id,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        method = "sendMessage"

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

    async def process_channel_post(self, token, channel_id, post, signature, promo):
        text = post.get("text") or post.get("caption") or ""
        final_content = promo if text.strip() == "1" else f"{self.apply_tools(text)}\n\n{signature}"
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

    async def send_admin_panel(self, token, channel_id, chat_id, admin_id, max_total):
        admin_msg = (
            f"✨ <b>پنل مدیریت فوق‌سریع Yoshik</b> ✨\n\n"
            f"👤 <b>شناسه ادمین:</b> <code>{admin_id}</code>\n"
            f"📢 <b>کانال متصل:</b> <code>{channel_id}</code>\n\n"
            f"⚡️ <b>وضعیت ربات:</b> کاملاً پایدار (بدون قطعی)\n"
            f"📊 <b>سقف هر راند ارسال:</b> تا {max_total} پست همزمان\n"
            f"🛡 <b>سیستم ضد Flood:</b> فعال (ضد ارور 429)\n"
            f"🏷 <b>واترمارک خودکار:</b> فعال روی تمام مدیاها\n\n"
            f"💡 <i>نکته: برای بررسی زنده وضعیت سیستم می‌توانید دستور /status را ارسال کنید.</i>"
        )
        keyboard = {
            "keyboard": [
                [{"text": "❤️‍🔥 شروع مجدد"}, {"text": "📊 وضعیت سیستم"}]
            ],
            "resize_keyboard": True
        }
        body = {"chat_id": chat_id, "text": admin_msg, "parse_mode": "HTML", "reply_markup": keyboard}
        await self.telegram_call(token, "sendMessage", body)
        return Response("OK")

    async def send_status_report(self, token, channel_id, chat_id):
        # بررسی اتصال واقعی به تلگرام
        webhook_info = await self.telegram_call(token, "getWebhookInfo")
        result = webhook_info.get("result", {})
        
        url_status = result.get("url", "ثبت نشده")
        pending = result.get("pending_update_count", 0)
        last_err = result.get("last_error_message", "هیچ خطایی وجود ندارد (عالی)")

        report = (
            "📊 <b>گزارش زنده وضعیت سرور:</b>\n\n"
            f"🔗 <b>آدرس وب‌هوک:</b> <code>{url_status}</code>\n"
            f"📬 <b>پیام‌های در انتظار تلگرام:</b> <code>{pending}</code>\n"
            f"⚠️ <b>آخرین وضعیت خطا:</b> <i>{last_err}</i>\n\n"
            "🟢 <b>نتیجه:</b> ورکر با بالاترین سرعت و بدون وقفه آماده پردازش است."
        )
        await self.telegram_call(token, "sendMessage", {
            "chat_id": chat_id,
            "text": report,
            "parse_mode": "HTML"
        })
        return Response("OK")
