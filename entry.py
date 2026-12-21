"""
Bale Bot 3.0 - Direct High-Speed Relay
رله مستقیم و بدون تاخیر بله به گیت‌هاب اکشنز
"""

from workers import WorkerEntrypoint, Response, fetch
import json
import re
from urllib.parse import urlparse


def get_var(env, key: str, default: str = "") -> str:
    val = getattr(env, key, None)
    return str(val).strip() if val is not None else default


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        parsed_url = urlparse(request.url)
        path = parsed_url.path.rstrip("/") or "/"

        base_url = get_var(self.env, "WORKER_URL") or f"{parsed_url.scheme}://{parsed_url.netloc}"
        panel_uuid = get_var(self.env, "PANEL_UUID", "8f3b4e12-c7a5-4921-96d8-e32a67cb91f4")
        panel_prefix = f"/{panel_uuid}"
        bale_token = get_var(self.env, "BALE_BOT_TOKEN")
        admin_chat_id = get_var(self.env, "ADMIN_CHAT_ID")

        # صفحه ریشه
        if path == "/":
            return Response(
                "Bale Bot 3.0 Edge Relay is Active.",
                headers={"Content-Type": "text/plain; charset=utf-8"},
            )

        # پنل مدیریت وب
        if path == panel_prefix:
            return Response(
                render_dashboard(self.env, base_url, panel_uuid),
                headers={"Content-Type": "text/html; charset=utf-8"},
            )

        # تنظیم وب‌هوک
        if path == f"{panel_prefix}/api/set-webhook":
            if not bale_token:
                return Response.json({"ok": False, "description": "BALE_BOT_TOKEN موجود نیست."}, status=400)

            webhook_target = f"{base_url}/webhook"
            res = await fetch(
                f"https://tapi.bale.ai/bot{bale_token}/setWebhook",
                method="POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps({"url": webhook_target}),
            )
            data = await res.json()

            if data.get("ok") and admin_chat_id:
                notify = (
                    "🟢 **وب‌هوک بله بات متصل شد!**\n"
                    f"🌐 نشانی ورکر:\n`{base_url}`\n\n"
                    f"🔐 پنل مدیریت:\n{base_url}/{panel_uuid}"
                )
                await send_bale_message(self.env, admin_chat_id, notify)

            return Response.json(data)

        # استعلام وضعیت وب‌هوک
        if path == f"{panel_prefix}/api/webhook-info":
            res = await fetch(f"https://tapi.bale.ai/bot{bale_token}/getWebhookInfo")
            data = await res.json()
            return Response.json(data)

        # ==============================================================================
        # 🚀 دریافت پیام از چت بله و پرتاب مستقیم به گیت‌هاب (POST /webhook)
        # ==============================================================================
        if path == "/webhook" and request.method == "POST":
            try:
                update = await request.json()
                if isinstance(update, dict):
                    await process_incoming_update(self.env, update, base_url, panel_uuid)
            except Exception as e:
                print(f"Webhook update error: {e}")

            return Response("OK", status=200)

        return Response("Not Found", status=404)


# ==============================================================================
# پردازش مستقیم پیام‌ها بدون معطلی
# ==============================================================================
async def process_incoming_update(env, update: dict, base_url: str, panel_uuid: str):
    message = update.get("message")
    if not isinstance(message, dict):
        return

    chat = message.get("chat") or {}
    sender = message.get("from") or {}

    admin_chat_id = get_var(env, "ADMIN_CHAT_ID")
    chat_id = str(chat.get("id", "")).strip()
    sender_id = str(sender.get("id", "")).strip()

    # امنیت: فقط به آیدی مشخص‌شده خودتان پاسخ می‌دهد
    if not admin_chat_id or (chat_id != admin_chat_id and sender_id != admin_chat_id):
        return

    text = (message.get("text") or "").strip()
    if not text:
        return

    panel_url = f"{base_url}/{panel_uuid}"
    repo = get_var(env, "GITHUB_REPO")
    gh_pat = get_var(env, "GITHUB_PAT")
    workflow = get_var(env, "WORKFLOW_FILE", "bale_bot.yml")
    branch = get_var(env, "GIT_BRANCH", "main")

    # منوی استارت
    if text in ("/start", "منو", "شروع", "سلام"):
        msg = (
            "سلام رفیق! 👋 بله بات ۳.۰ آماده به کار است.\n\n"
            f"📦 **مخزن فعال:** `{repo}`\n"
            f"🔐 **پنل ورکر:**\n{panel_url}\n\n"
            "دستورت رو بفرست تا مستقیم به اکشنز بره."
        )
        await send_bale_menu(env, chat_id, msg)
        return

    # راهنماها
    if "اسکرین" in text:
        help_msg = (
            "📸 **دستورات اسکرین‌شات:**\n"
            "• `بک-آپ-(https://example.com)`\n"
            "• `بک-آپ-(https://example.com(کل))`\n"
            "• `بک-آپ-(https://example.com)-(txt)-(کانال)`"
        )
        await send_bale_message(env, chat_id, help_msg)
        return

    if "دانلود" in text:
        help_msg = (
            "📥 **دستورات دانلودر:**\n"
            "• `بک-آپ-دانلود-(https://site.com/file.zip)`\n"
            "• `بک-آپ-دانلود-(https://site.com/video.m3u8)`\n"
            "• `بک-آپ-دانلود-(https://site.com/file.apk)-(کانال)`"
        )
        await send_bale_message(env, chat_id, help_msg)
        return

    if "لیست" in text or "دستورات" in text:
        full_help = (
            "📋 **لیست دستورات:**\n"
            "• `بک-آپ-(https://example.com)`\n"
            "• `بک-آپ-دانلود-(https://site.com/file.zip)`\n"
            "• `5-تست`\n"
            "• `اکشنز-پاک`"
        )
        await send_bale_message(env, chat_id, full_help)
        return

    if "وضعیت" in text:
        await send_bale_message(env, chat_id, f"🟢 ورکر فعال است.\nپنل:\n{panel_url}")
        return

    # ترجمه کلیدهای تستی
    dispatch_cmd = text
    if "5-تست" in text or "پینگ" in text:
        dispatch_cmd = "5-تست"
    elif "اکشنز-پاک" in text or "پاک‌سازی" in text:
        dispatch_cmd = "اکشنز-پاک"

    # بررسی دستورات مجاز
    is_valid = bool(
        re.search(
            r"^(بک[\s\-\u200c]*آپ|تست[\s\-\u200c]*5|5[\s\-\u200c]*تست|تست[\s\-\u200c]*بله|اکشنز[\s\-\u200c]*پاک|شناسه[\s\-\u200c]*چت|شناسه[\s\-\u200c]*کانال)",
            dispatch_cmd,
        )
    )
    if not is_valid:
        await send_bale_message(env, chat_id, "⚠️ دستور تعریف‌نشده است! از منو استفاده کنید.")
        return

    # ۱. ارسال تاییدیه آنی به چت (زیر ۲۰۰ میلی‌ثانیه)
    await send_bale_message(env, chat_id, "🚀 **دستور تایید شد!** در حال پرتاب به GitHub Actions...")

    # ۲. شلیک مستقیم به گیت‌هاب اکشنز (بدون اتلاف وقت)
    try:
        gh_res = await fetch(
            f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches",
            method="POST",
            headers={
                "Authorization": f"Bearer {gh_pat}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "Bale-Bot-3.0",
                "Content-Type": "application/json",
            },
            body=json.dumps({"ref": branch, "inputs": {"manual_command": dispatch_cmd}}),
        )

        if gh_res.status == 204:
            await send_bale_message(env, chat_id, "✅ **اکشنز استارت خورد!** منتظر نتیجه باشید.")
        else:
            err = await gh_res.text()
            await send_bale_message(env, chat_id, f"❌ خطا در اتصال گیت‌هاب (کد {gh_res.status}):\n`{err[:150]}`")
    except Exception as e:
        await send_bale_message(env, chat_id, f"❌ خطای شبکه: {e}")


async def send_bale_message(env, chat_id: str, text: str):
    token = get_var(env, "BALE_BOT_TOKEN")
    try:
        await fetch(
            f"https://tapi.bale.ai/bot{token}/sendMessage",
            method="POST",
            headers={"Content-Type": "application/json"},
            body=json.dumps({"chat_id": chat_id, "text": text}),
        )
    except Exception as e:
        print(f"Send message error: {e}")


async def send_bale_menu(env, chat_id: str, text: str):
    token = get_var(env, "BALE_BOT_TOKEN")
    keyboard = {
        "keyboard": [
            [{"text": "📸 راهنمای اسکرین‌شات"}, {"text": "📥 راهنمای دانلودر"}],
            [{"text": "⚡ لیست کامل دستورات"}, {"text": "📊 وضعیت ورکر"}],
            [{"text": "🧪 سنجش پینگ (5-تست)"}, {"text": "🧹 پاک‌سازی تاریخچه (اکشنز-پاک)"}],
        ],
        "resize_keyboard": True,
    }
    try:
        await fetch(
            f"https://tapi.bale.ai/bot{token}/sendMessage",
            method="POST",
            headers={"Content-Type": "application/json"},
            body=json.dumps({"chat_id": chat_id, "text": text, "reply_markup": keyboard}),
        )
    except Exception as e:
        print(f"Send menu error: {e}")


def render_dashboard(env, base_url: str, panel_uuid: str) -> str:
    repo = get_var(env, "GITHUB_REPO", "-")
    admin = get_var(env, "ADMIN_CHAT_ID", "-")
    panel_full_url = f"{base_url}/{panel_uuid}"
    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>پنل مدیریت ورکر</title>
    <style>
        body {{ background:#050811; color:#fff; font-family:sans-serif; display:flex; align-items:center; justify-content:center; min-height:100vh; margin:0; }}
        .card {{ background:#0d1424; border:1px solid #1e293b; padding:2rem; border-radius:20px; width:450px; text-align:center; }}
        .btn {{ background:#0284c7; color:#fff; padding:10px 20px; border-radius:10px; border:none; cursor:pointer; font-weight:bold; margin-top:10px; width:100%; }}
        .box {{ background:#03060d; padding:10px; border-radius:10px; margin-top:15px; font-family:monospace; color:#38bdf8; text-align:left; font-size:12px; }}
    </style>
</head>
<body>
    <div class="card">
        <h3>🐍 کنترلر ورکر بله بات</h3>
        <p style="color:#94a3b8; font-size:13px;">مخزن: {repo} | ادمین: {admin}</p>
        <button class="btn" onclick="setWh()">🔄 ثبت وب‌هوک در بله</button>
        <button class="btn" style="background:#1e293b;" onclick="infoWh()">📊 استعلام وضعیت وب‌هوک</button>
        <pre class="box" id="res">> آماده...</pre>
    </div>
    <script>
        async function setWh() {{
            document.getElementById('res').innerText = 'در حال ثبت...';
            const r = await fetch('/{panel_uuid}/api/set-webhook');
            document.getElementById('res').innerText = JSON.stringify(await r.json(), null, 2);
        }}
        async function infoWh() {{
            document.getElementById('res').innerText = 'در حال استعلام...';
            const r = await fetch('/{panel_uuid}/api/webhook-info');
            document.getElementById('res').innerText = JSON.stringify(await r.json(), null, 2);
        }}
    </script>
</body>
</html>"""
