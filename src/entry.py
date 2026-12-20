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
    MAX_TOTAL_POSTS = 20

    async def fetch(self, request):
        try:
            bot_token = getattr(self.env, "BOT_TOKEN", None)
            channel_id = str(getattr(self.env, "CHANNEL_ID", "")).replace("ID:", "").strip()
            my_chat_id = str(getattr(self.env, "MY_CHAT_ID", "")).strip() if getattr(self.env, "MY_CHAT_ID", None) else None

            if not bot_token:
                return Response("❌ متغیر BOT_TOKEN در فایل wrangler.toml تنظیم نشده است!")

            # ۱. ست کردن خودکار وب‌هوک به محض باز کردن آدرس در مرورگر (GET)
            if request.method == "GET":
                parsed_url = urlparse(request.url)
                base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"

                set_hook_url = f"https://api.telegram.org/bot{bot_token}/setWebhook?url={base_url}"
                res = await fetch(set_hook_url)
                res_text = await res.text()
                res_data = json.loads(res_text)

                if res_data.get("ok"):
                    if my_chat_id:
                        msg = (
                            "🚀 <b>سرویس ربات Yoshik با موفقیت فعال شد!</b>\n\n"
                            f"🌐 <b>آدرس ورکر:</b>\n<code>{base_url}</code>\n\n"
                            "✅ وب‌هوک به صورت خودکار بر روی تلگرام ثبت گردید.\n"
                            "⚡️ ربات اکنون آماده دریافت و انتشار پست‌ها می‌باشد."
                        )
                        await self.send_raw_message(bot_token, my_chat_id, msg)

                    return Response(
                        f"✅ عالی! وب‌هوک با موفقیت روی {base_url} ست شد.\n"
                        f"پیام فعال‌سازی برای اکانت تلگرام شما ارسال گردید."
                    )
                else:
                    return Response(f"❌ خطای تلگرام: {res_data.get('description')}")

            # ۲. دریافت و پردازش پیام‌های تلگرام (POST)
            if request.method == "POST":
                req_text = await request.text()
                if not req_text:
                    return Response("OK")
                
                update = json.loads(req_text)

                message = update.get("message")
                if message and message.get("chat", {}).get("type") == "private":
                    chat_id = str(message.get("chat", {}).get("id"))
                    from_id = str(message.get("from", {}).get("id"))

                    # فقط خودتان دسترسی دارید
                    if my_chat_id and from_id != my_chat_id:
                        return Response("OK")

                    text = message.get("text", "")
                    if text in ("/start", "❤️‍🔥 شروع مجدد"):
                        return await self.send_admin_panel(bot_token, channel_id, chat_id, from_id, self.MAX_TOTAL_POSTS)

                    return await self.handle_queue_upload(bot_token, channel_id, message, self.SIGNATURE, self.PROMO, self.MAX_TOTAL_POSTS)

                # ادیت خودکار پست‌های ارسال شده در کانال
                post = update.get("channel_post")
                if post and str(post.get("chat", {}).get("id")) == channel_id and not update.get("edited_channel_post"):
                    await self.process_channel_post(bot_token, channel_id, post, self.SIGNATURE, self.PROMO)

                return Response("OK")

            return Response("Yoshik Bot Running 🚀")

        except Exception as e:
            err_details = traceback.format_exc()
            return Response(f"Internal Worker Error:\n{err_details}")

    def apply_tools(self, text: str) -> str:
        if not text:
            return ""
        text = re.sub(r'[\{\(](https?://\S+)[\}\)]', r'<tg-spoiler><a href="\1">این یک لینک است</a></tg-spoiler>', text)
        text = re.sub(r'(?<!">)(https?://\S+)', r'<a href="\1">این یک لینک است</a>', text)
        text = re.sub(r'[\{\(](?!<a href)([\s\S]+?)[\}\)]', r'<tg-spoiler>\1</tg-spoiler>', text)
        return text

    async def handle_queue_upload(self, token, channel_id, msg, signature, promo, max_total):
        input_text = msg.get("text") or msg.get("caption") or ""
        is_forwarded = bool(msg.get("forward_from") or msg.get("forward_from_chat"))
        messages = []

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
        elif "\n" in input_text and not (msg.get("photo") or msg.get("video") or msg.get("document")):
            lines = [l for l in input_text.split("\n") if l.strip()]
            for line in lines[:max_total]:
                messages.append({
                    "type": "text",
                    "mediaId": None,
                    "caption": None,
                    "text": signature if is_forwarded else f"{self.apply_tools(line)}\n\n{signature}"
                })
        elif msg.get("photo") or msg.get("video") or msg.get("document"):
            media_type = 'photo' if msg.get("photo") else ('video' if msg.get("video") else 'document')
            media_id = msg["photo"][-1]["file_id"] if msg.get("photo") else (msg["video"]["file_id"] if msg.get("video") else msg["document"]["file_id"])
            messages.append({
                "type": media_type,
                "mediaId": media_id,
                "caption": signature if is_forwarded else f"{self.apply_tools(input_text)}\n\n{signature}",
                "text": None
            })
        else:
            messages.append({
                "type": "text",
                "mediaId": None,
                "caption": None,
                "text": signature if is_forwarded else f"{self.apply_tools(input_text)}\n\n{signature}"
            })

        if len(messages) > max_total:
            messages = messages[:max_total]

        tasks = [self.send_single_message(token, channel_id, m) for m in messages]
        await asyncio.gather(*tasks, return_exceptions=True)
        return Response("OK")

    async def send_single_message(self, token, channel_id, message):
        try:
            method = "sendMessage"
            body = {"chat_id": channel_id, "parse_mode": "HTML", "disable_web_page_preview": True}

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
                method = "sendMessage"
                body["text"] = message.get("text") or message.get("caption") or "پیام بدون محتوا"

            url = f"https://api.telegram.org/bot{token}/{method}"
            await fetch(url, method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(body))
            return True
        except Exception:
            return False

    async def process_channel_post(self, token, channel_id, post, signature, promo):
        try:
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
            url = f"https://api.telegram.org/bot{token}/{method}"
            await fetch(url, method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(body))
        except Exception:
            pass

    async def send_raw_message(self, token, chat_id, text):
        try:
            url = f"https://api.telegram.org/bot{token}/sendMessage"
            await fetch(url, method="POST", headers={"Content-Type": "application/json"}, body=json.dumps({
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True
            }))
        except Exception:
            pass

    async def send_admin_panel(self, token, channel_id, chat_id, admin_id, max_total):
        admin_msg = (
            f"✨ <b>پنل مدیریت Yoshik (Python)</b> ✨\n\n"
            f"👤 <b>شناسه:</b> <code>{admin_id}</code>\n"
            f"📢 <b>کانال:</b> <code>{channel_id}</code>\n\n"
            f"✅ <b>وضعیت:</b> سیستم فعال\n"
            f"📊 <b>سقف پست:</b> حداکثر {max_total} پست\n"
            f"🔄 <b>ارسال:</b> همزمان و فوق‌سریع"
        )
        keyboard = {"keyboard": [[{"text": "❤️‍🔥 شروع مجدد"}]], "resize_keyboard": True}
        body = {"chat_id": chat_id, "text": admin_msg, "parse_mode": "HTML", "reply_markup": keyboard}
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        await fetch(url, method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(body))
        return Response("OK")
