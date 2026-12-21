"""
Bale Bot 3.0 - High-Speed Launcher Relay (Catapult Mode)
ورکر پرتاب‌کننده موشکی: دریافت دستور -> شلیک به گیت‌هاب -> ارسال رسید تایید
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
            return Response("Bale Bot Launcher Relay is Active.", headers={"Content-Type": "text/plain; charset=utf-8"})

        # پنل مدیریت وب
        if path == panel_prefix:
            return Response(render_dashboard(self.env, base_url, panel_uuid), headers={"Content-Type": "text/html; charset=utf-8"})

        # ثبت وب‌هوک ربات ورکر
        if path == f"{panel_prefix}/api/set-webhook":
            if not bale_token:
                return Response.json({"ok": False, "description": "توکن ربات ورکر تنظیم نشده است."}, status=400)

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
                    "🚀 **ربات پرتاب‌کننده ورکر با موفقیت متصل شد!**\n"
                    f"🌐 نشانی ورکر:\n`{base_url}`\n\n"
                    f"🔐 پنل مدیریت:\n{base_url}/{panel_uuid}\n\n"
                    "از این پس هر دستوری در این چت ارسال کنید، در کسری از ثانیه به گیت‌هاب اکشنز پرتاب می‌شود."
                )
                await send_launcher_msg(self.env, admin_chat_id, notify)

            return Response.json(data)

        # استعلام وب‌هوک
        if path == f"{panel_prefix}/api/webhook-info":
            res = await fetch(f"https://tapi.bale.ai/bot{bale_token}/getWebhookInfo")
            data = await res.json()
            return Response.json(data)

        # ==============================================================================
        # ⚡ دریافت وب‌هوک و پرتاب فوری به گیت‌هاب اکشنز (POST /webhook)
        # ==============================================================================
        if path == "/webhook" and request.method == "POST":
            try:
                update = await request.json()
                if isinstance(update, dict):
                    await handle_catapult(self.env, update, base_url, panel_uuid)
            except Exception as e:
                print(f"Catapult error: {e}")

            return Response("OK", status=200)

        return Response("Not Found", status=404)


# ==============================================================================
# موتور پرتاب (Launcher Logic)
# ==============================================================================
async def handle_catapult(env, update: dict, base_url: str, panel_uuid: str):
    message = update.get("message")
    if not isinstance(message, dict):
        return

    chat = message.get("chat") or {}
    sender = message.get("from") or {}

    admin_chat_id = get_var(env, "ADMIN_CHAT_ID")
    chat_id = str(chat.get("id", "")).strip()
    sender_id = str(sender.get("id", "")).strip()

    # امنیت چت: فقط ادمین مجاز است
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
            "سلام رفیق! 👋 **ربات پرتاب‌کننده ورکر آماده به شلیک است.** 🚀\n\n"
            f"📦 **مخزن متصل:** `{repo}`\n"
            f"🔐 **پنل وب:**\n{panel_url}\n\n"
            "دستور خود را بفرستید تا فوراً به گیت‌هاب ارسال شود (خروجی توسط ربات اصلی تحویل داده می‌شود)."
        )
        await send_launcher_menu(env, chat_id, msg)
        return

    # راهنماها
    if "اسکرین" in text:
        await send_launcher_msg(env, chat_id, "📸 **فرمت اسکرین‌شات:**\n`بک-آپ-(https://example.com)`\n`بک-آپ-(https://example.com(کل))`")
        return

    if "دانلود" in text:
        await send_launcher_msg(env, chat_id, "📥 **فرمت دانلودر:**\n`بک-آپ-دانلود-(https://site.com/file.zip)`\n`بک-آپ-دانلود-(https://site.com/video.m3u8)`")
        return

    if "لیست" in text or "دستورات" in text:
        await send_launcher_msg(env, chat_id, "📋 **دستورات:**\n• `بک-آپ-(لینک)`\n• `بک-آپ-دانلود-(لینک)`\n• `5-تست`\n• `اکشنز-پاک`")
        return

    if "وضعیت" in text:
        await send_launcher_msg(env, chat_id, f"🟢 ورکر آنلاین است.\nپنل:\n{panel_url}")
        return

    # تطابق دکمه‌های تستی
    dispatch_cmd = text
    if "5-تست" in text or "پکت" in text or "پینگ" in text:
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
        await send_launcher_msg(env, chat_id, "⚠️ این دستور تعریف نشده است رفیق! از منو استفاده کنید.")
        return

    # ==============================================================================
    # 🎯 شلیک مستقیم به گیت‌هاب و ارسال رسید تایید
    # ==============================================================================
    try:
        gh_res = await fetch(
            f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches",
            method="POST",
            headers={
                "Authorization": f"Bearer {gh_pat}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "Bale-Bot-Launcher",
                "Content-Type": "application/json",
            },
            body=json.dumps({"ref": branch, "inputs": {"manual_command": dispatch_cmd}}),
        )

        # اگر با موفقیت دیسپچ شد (کد 204)
        if gh_res.status == 204:
            receipt = (
                "🎯 **رسید پرتاب ورکر:**\n"
                f"دستور `{dispatch_cmd[:35]}` با موفقیت به گیت‌هاب اکشنز شلیک شد! ✅\n\n"
                "⏳ اکنون ربات اصلی خروجی و پاسخ نهایی را به زودی برایتان ارسال خواهد کرد..."
            )
            await send_launcher_msg(env, chat_id, receipt)
        else:
            err = await gh_res.text()
            await send_launcher_msg(env, chat_id, f"❌ خطا در پرتاب به گیت‌هاب (کد {gh_res.status}):\n`{err[:140]}`")

    except Exception as e:
        await send_launcher_msg(env, chat_id, f"❌ خطای شبکه ورکر: {e}")


async def send_launcher_msg(env, chat_id: str, text: str):
    token = get_var(env, "BALE_BOT_TOKEN")
    try:
        await fetch(
            f"https://tapi.bale.ai/bot{token}/sendMessage",
            method="POST",
            headers={"Content-Type": "application/json"},
            body=json.dumps({"chat_id": chat_id, "text": text}),
        )
    except Exception as e:
        print(f"Bale send error: {e}")


async def send_launcher_menu(env, chat_id: str, text: str):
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
        print(f"Bale menu error: {e}")


def render_dashboard(env, base_url: str, panel_uuid: str) -> str:
    repo = get_var(env, "GITHUB_REPO", "-")
    admin = get_var(env, "ADMIN_CHAT_ID", "-")
    panel_full_url = f"{base_url}/{panel_uuid}"
    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>پنل پرتاب‌کننده ورکر</title>
    <style>
        body {{ background:#050811; color:#fff; font-family:sans-serif; display:flex; align-items:center; justify-content:center; min-height:100vh; margin:0; }}
        .card {{ background:#0d1424; border:1px solid #1e293b; padding:2rem; border-radius:20px; width:450px; text-align:center; }}
        .btn {{ background:#0284c7; color:#fff; padding:10px 20px; border-radius:10px; border:none; cursor:pointer; font-weight:bold; margin-top:10px; width:100%; }}
        .box {{ background:#03060d; padding:10px; border-radius:10px; margin-top:15px; font-family:monospace; color:#38bdf8; text-align:left; font-size:12px; }}
    </style>
</head>
<body>
    <div class="card">
        <h3>🚀 لانچر بله بات ۳.۰</h3>
        <p style="color:#94a3b8; font-size:13px;">مخزن: {repo} | ادمین: {admin}</p>
        <button class="btn" onclick="setWh()">🔄 اتصال وب‌هوک ربات لانچر</button>
        <button class="btn" style="background:#1e293b;" onclick="infoWh()">📊 وضعیت وب‌هوک</button>
        <pre class="box" id="res">> آماده پرتاب...</pre>
    </div>
    <script>
        async function setWh() {{
            document.getElementById('res').innerText = 'در حال اتصال...';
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
