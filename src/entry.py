import json
import re
import asyncio
from workers import WorkerEntrypoint, Response, fetch

class Default(WorkerEntrypoint):
    SIGNATURE = "👑 #Yoshik_2025 | @Yoshik_2025 👑"
    PROMO = (
        "⚡️ <b>دوستانی که دنبال وی‌پی‌ان V2Ray رایگان هستند!</b> ⚡️\n\n"
        "🌀 اتصال پرسرعت از طریق ربات اختصاصی:\n👇👇👇\n"
        "🤖 @Yoshik_2025BOT 👈\n\n"
        "✨ <i>با یوشیک، همیشه متصل بمانید...</i> ✨"
    )
    MAX_TOTAL_POSTS = 20
    MAX_BATCH_SIZE = 20

    async def fetch(self, request):
        # دریافت متغیرهای محیطی از تنظیمات کلودفلر
        bot_token = getattr(self.env, "BOT_TOKEN", None)
        channel_id = str(getattr(self.env, "CHANNEL_ID", ""))
        my_chat_id = str(getattr(self.env, "MY_CHAT_ID", "")) if getattr(self.env, "MY_CHAT_ID", None) else None

        if request.method == "POST":
            try:
                update = await request.json()

                # ۱. مدیریت چت خصوصی و دستورات
                message = update.get("message")
                if message and message.get("chat", {}).get("type") == "private":
                    chat_id = str(message.get("chat", {}).get("id"))
                    from_user = message.get("from", {})
                    from_id = str(from_user.get("id"))

                    # بررسی ادمین (در صورت تنظیم MY_CHAT_ID)
                    if my_chat_id and from_id != my_chat_id:
                        return Response("OK")

                    text = message.get("text", "")
                    if text in ("/start", "❤️‍🔥 شروع مجدد"):
                        return await self.send_admin_panel(bot_token, channel_id, chat_id, from_id, self.MAX_TOTAL_POSTS)

                    # پردازش آپلود و صف
                    return await self.handle_queue_upload(
                        bot_token, channel_id, message, self.SIGNATURE, self.PROMO, self.MAX_TOTAL_POSTS
                    )

                # ۲. مدیریت پست‌های کانال (ادیت خودکار)
                post = update.get("channel_post")
                if post and str(post.get("chat", {}).get("id")) == channel_id and not update.get("edited_channel_post"):
                    await self.process_channel_post(bot_token, channel_id, post, self.SIGNATURE, self.PROMO)

            except Exception:
                return Response("OK")

        return Response("Yoshik Queue Bot 🚀 (Python)")

    def apply_tools(self, text: str) -> str:
        if not text:
            return ""
        # جایگزینی لینک‌های داخل پرانتز یا آکاردئون با اسپویلر لینک
        text = re.sub(
            r'[\{\(](https?://\S+)[\}\)]',
            r'<tg-spoiler><a href="\1">این یک لینک است</a></tg-spoiler>',
            text
        )
        # جایگزینی لینک‌های خام
        text = re.sub(
            r'(?<!">)(https?://\S+)',
            r'<a href="\1">این یک لینک است</a>',
            text
        )
        # اعمال اسپویلر به متون داخل {} یا ()
        text = re.sub(
            r'[\{\(](?!<a href)([\s\S]+?)[\}\)]',
            r'<tg-spoiler>\1</tg-spoiler>',
            text
        )
        return text

    async def handle_queue_upload(self, token, channel_id, msg, signature, promo, max_total):
        input_text = msg.get("text") or msg.get("caption") or ""
        is_forwarded = bool(msg.get("forward_from") or msg.get("forward_from_chat"))
        messages = []

        # حالت ۱: ارسال بر اساس عدد تکرار (مثلا 5)
        num_match = re.match(r"^(\d+)$", input_text.strip())
        if num_match:
            count = min(int(num_match.group(1)), max_total)
            
            media_type = 'photo' if msg.get("photo") else ('video' if msg.get("video") else ('document' if msg.get("document") else 'text'))
            media_id = None
            if msg.get("photo"):
                media_id = msg["photo"][-1]["file_id"]
            elif msg.get("video"):
                media_id = msg["video"]["file_id"]
            elif msg.get("document"):
                media_id = msg["document"]["file_id"]

            for _ in range(count):
                messages.append({
                    "type": media_type,
                    "mediaId": media_id,
                    "caption": promo,
                    "text": None if media_id else promo
                })

        # حالت ۲: لیست چند خطی (فقط متن)
        elif "\n" in input_text and not (msg.get("photo") or msg.get("video") or msg.get("document")):
            lines = [l for l in input_text.split("\n") if l.strip()]
            for line in lines[:max_total]:
                messages.append({
                    "type": "text",
                    "mediaId": None,
                    "caption": None,
                    "text": signature if is_forwarded else f"{self.apply_tools(line)}\n\n{signature}"
                })

        # حالت ۳: مدیا به همراه کپشن
        elif msg.get("photo") or msg.get("video") or msg.get("document"):
            if msg.get("photo"):
                media_type = 'photo'
                media_id = msg["photo"][-1]["file_id"]
            elif msg.get("video"):
                media_type = 'video'
                media_id = msg["video"]["file_id"]
            else:
                media_type = 'document'
                media_id = msg["document"]["file_id"]

            messages.append({
                "type": media_type,
                "mediaId": media_id,
                "caption": signature if is_forwarded else f"{self.apply_tools(input_text)}\n\n{signature}",
                "text": None
            })

        # حالت ۴: متن تک خطی
        else:
            messages.append({
                "type": "text",
                "mediaId": None,
                "caption": None,
                "text": signature if is_forwarded else f"{self.apply_tools(input_text)}\n\n{signature}"
            })

        if len(messages) > max_total:
            messages = messages[:max_total]
        if not messages:
            return Response("OK")

        # ارسال همزمان همه پیام‌ها با استفاده از asyncio
        tasks = [self.send_single_message(token, channel_id, m) for m in messages]
        await asyncio.gather(*tasks, return_exceptions=True)

        return Response("OK")

    async def send_single_message(self, token, channel_id, message):
        try:
            method = "sendMessage"
            body = {
                "chat_id": channel_id,
                "parse_mode": "HTML",
                "disable_web_page_preview": True
            }

            if message["type"] == "photo" and message.get("mediaId"):
                method = "sendPhoto"
                body["photo"] = message["mediaId"]
                if message.get("caption"):
                    body["caption"] = message["caption"]
            elif message["type"] == "video" and message.get("mediaId"):
                method = "sendVideo"
                body["video"] = message["mediaId"]
                if message.get("caption"):
                    body["caption"] = message["caption"]
            elif message["type"] == "document" and message.get("mediaId"):
                method = "sendDocument"
                body["document"] = message["mediaId"]
                if message.get("caption"):
                    body["caption"] = message["caption"]
            else:
                method = "sendMessage"
                body["text"] = message.get("text") or message.get("caption") or "پیام بدون محتوا"

            url = f"https://api.telegram.org/bot{token}/{method}"
            
            # ارسال با مهلت زمانی ۵ ثانیه (Timeout)
            response = await asyncio.wait_for(
                fetch(
                    url,
                    method="POST",
                    headers={"Content-Type": "application/json"},
                    body=json.dumps(body)
                ),
                timeout=5.0
            )
            return response.ok if hasattr(response, "ok") else (response.status == 200)
        except Exception:
            return False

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

        try:
            url = f"https://api.telegram.org/bot{token}/{method}"
            await fetch(
                url,
                method="POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps(body)
            )
        except Exception:
            pass

    async def send_admin_panel(self, token, channel_id, chat_id, admin_id, max_total):
        admin_msg = (
            f"✨ <b>پنل مدیریت فوق‌بهینه Yoshik</b> ✨\n\n"
            f"👤 <b>شناسه:</b> <code>{admin_id}</code>\n"
            f"📢 <b>کانال:</b> <code>{channel_id}</code>\n\n"
            f"✅ <b>وضعیت:</b> سیستم صف‌بندی فعال (نسخه پایتون)\n"
            f"📊 <b>سقف پست:</b> حداکثر {max_total} پست\n"
            f"🔄 <b>ارسال:</b> همزمان و فوق‌سریع\n\n"
            f"💡 اگر عددی مثل ۳۱ بفرستید، فقط ۲۰ تای اول ارسال میشه."
        )

        keyboard = {
            "keyboard": [[{"text": "❤️‍🔥 شروع مجدد"}]],
            "resize_keyboard": True
        }

        body = {
            "chat_id": chat_id,
            "text": admin_msg,
            "parse_mode": "HTML",
            "reply_markup": keyboard
        }

        url = f"https://api.telegram.org/bot{token}/sendMessage"
        await fetch(
            url,
            method="POST",
            headers={"Content-Type": "application/json"},
            body=json.dumps(body)
        )
        return Response("OK")
