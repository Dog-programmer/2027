from workers import WorkerEntrypoint, Response
from js import fetch, Headers
import json
import re
from urllib.parse import urlparse

class Default(WorkerEntrypoint):
    async def fetch(self, request):
        parsed_url = urlparse(request.url)
        path = parsed_url.path
        base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"

        # ۱. پنل وب داشبورد مدیریتی
        if path in ("/", "/dashboard"):
            html_content = render_dashboard(self.env, base_url)
            headers = Headers.new([("Content-Type", "text/html; charset=utf-8")])
            return Response.new(html_content, headers=headers)

        # ۲. وب‌سرویس تنظیم خودکار وب‌هوک
        if path == "/api/set-webhook":
            webhook_url = f"{base_url}/webhook"
            payload = json.dumps({"url": webhook_url})
            headers = Headers.new([("Content-Type", "application/json")])
            res = await fetch(
                f"https://tapi.bale.ai/bot{self.env.BALE_BOT_TOKEN}/setWebhook",
                method="POST",
                headers=headers,
                body=payload
            )
            data = await res.text()
            resp_headers = Headers.new([("Content-Type", "application/json; charset=utf-8")])
            return Response.new(data, headers=resp_headers)

        # ۳. استعلام وضعیت وب‌هوک
        if path == "/api/webhook-info":
            res = await fetch(f"https://tapi.bale.ai/bot{self.env.BALE_BOT_TOKEN}/getWebhookInfo")
            data = await res.text()
            resp_headers = Headers.new([("Content-Type", "application/json; charset=utf-8")])
            return Response.new(data, headers=resp_headers)

        # ۴. دریافت آپدیت‌ها و پیام‌ها از بله
        if path == "/webhook" and request.method == "POST":
            try:
                body_text = await request.text()
                update = json.loads(body_text) if body_text else {}
                await handle_bale_update(self.env, update)
            except Exception as e:
                print(f"Error handling update: {e}")
            return Response.new("OK")

        return Response.new("Not Found", status=404)

async def handle_bale_update(env, update):
    message = update.get("message") or {}
    text = (message.get("text") or "").strip()
    chat = message.get("chat") or {}
    chat_id = str(chat.get("id", ""))

    if not text or not chat_id:
        return

    # بررسی امنیتی دسترسی ادمین
    if chat_id != str(env.ADMIN_CHAT_ID):
        await send_bale_message(env, chat_id, "⛔ دسترسی غیرمجاز. شما ادمین این ربات نیستید.")
        return

    if text in ("/start", "منو", "شروع"):
        welcome = (
            "سلام رفیق! 👋 به پنل هوشمند بله بات ۳.۰ خوش آمدی 👑\n\n"
            "🌐 وضعیت پل ارتباطی: آنلاین و متصل به ورکر پایتون 🐍\n"
            f"📦 مخزن: `{env.GITHUB_REPO}`\n\n"
            "از دکمه‌های زیر استفاده کن یا دستورت را مستقیماً بفرست:"
        )
        await send_bale_menu(env, chat_id, welcome)
        return

    if text == "📸 راهنمای اسکرین‌شات":
        help_msg = (
            "📸 **فرمت دستورهای تصویربرداری:**\n\n"
            "• `بک-آپ-(https://example.com)`\n"
            "• `بک-آپ-(https://example.com(کل))`\n"
            "• `بک-آپ-(https://example.com)-(txt)-(کانال)`"
        )
        await send_bale_message(env, chat_id, help_msg)
        return

    if text == "📥 راهنمای دانلودر":
        help_msg = (
            "📥 **فرمت دستورهای دانلود فایل و استریم:**\n\n"
            "• `بک-آپ-دانلود-(https://site.com/file.apk)`\n"
            "• `بک-آپ-دانلود-(https://site.com/video.m3u8)-(txt)`\n"
            "• `بک-آپ-دانلود-(https://site.com/file.zip)-(کانال)`"
        )
        await send_bale_message(env, chat_id, help_msg)
        return

    if text == "🔄 وضعیت ورکر":
        await send_bale_message(env, chat_id, "🟢 **ورکر پایتون کاملاً آنلاین و فعال است!**\nآماده ارسال دستورات به Actions.")
        return

    # تشخیص دستورات اجرایی و فعال‌سازی اکشنز
    if re.search(r"^(بک[\s\-\u200c]*آپ|تست5|تست[\s\-\u200c]*بله|اکشنز[\s\-\u200c]*پاک)", text):
        await send_bale_message(env, chat_id, "🚀 **دستور دریافت شد رفیق!**\nدر حال فعال‌سازی موتور پردازش GitHub Actions...")

        headers = Headers.new([
            ("Authorization", f"Bearer {env.GITHUB_PAT}"),
            ("Accept", "application/vnd.github+json"),
            ("User-Agent", "Bale-Bot-3.0-Python-Relay"),
            ("Content-Type", "application/json")
        ])
        body = json.dumps({"ref": "main", "inputs": {"manual_command": text}})
        gh_res = await fetch(
            f"https://api.github.com/repos/{env.GITHUB_REPO}/actions/workflows/bale_bot.yml/dispatches",
            method="POST",
            headers=headers,
            body=body
        )

        if gh_res.status == 204:
            await send_bale_message(env, chat_id, "✅ **اکشنز با موفقیت استارت خورد!**\nپردازش آغاز شد؛ گزارش‌ها و فایل‌ها مستقیماً ارسال خواهند شد.")
        else:
            err_text = await gh_res.text()
            await send_bale_message(env, chat_id, f"❌ **خطا در اتصال به گیت‌هاب (HTTP {gh_res.status}):**\n`{err_text[:200]}`\n💡 لطفاً توکن دسترسی را بررسی کنید.")

async def send_bale_message(env, chat_id, text):
    headers = Headers.new([("Content-Type", "application/json")])
    body = json.dumps({"chat_id": chat_id, "text": text})
    await fetch(
        f"https://tapi.bale.ai/bot{env.BALE_BOT_TOKEN}/sendMessage",
        method="POST",
        headers=headers,
        body=body
    )

async def send_bale_menu(env, chat_id, text):
    keyboard = {
        "keyboard": [
            [{"text": "📸 راهنمای اسکرین‌شات"}, {"text": "📥 راهنمای دانلودر"}],
            [{"text": "تست5"}, {"text": "اکشنز-پاک"}],
            [{"text": "🔄 وضعیت ورکر"}]
        ],
        "resize_keyboard": True
    }
    headers = Headers.new([("Content-Type", "application/json")])
    body = json.dumps({"chat_id": chat_id, "text": text, "reply_markup": keyboard})
    await fetch(
        f"https://tapi.bale.ai/bot{env.BALE_BOT_TOKEN}/sendMessage",
        method="POST",
        headers=headers,
        body=body
    )

def render_dashboard(env, base_url):
    version = getattr(env, "VERSION", "3.0")
    repo = getattr(env, "GITHUB_REPO", "مخزن اصلی")
    admin = getattr(env, "ADMIN_CHAT_ID", "نامشخص")
    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl" data-theme="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>داشبورد پایتونی بله بات v{version}</title>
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
        * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Tahoma, sans-serif; }}
        body {{ background: var(--bg); color: var(--text-main); min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 1.5rem; }}
        .dashboard {{ width: 100%; max-width: 860px; background: var(--card-bg); border: 1px solid var(--border); border-radius: 20px; padding: 2rem; box-shadow: 0 10px 40px rgba(0,0,0,0.5); }}
        .top-bar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.8rem; border-bottom: 1px solid var(--border); padding-bottom: 1rem; }}
        .brand {{ font-size: 1.3rem; font-weight: 800; color: var(--accent); }}
        .status-pill {{ font-size: 0.85rem; color: #4ade80; background: rgba(74,222,128,0.1); padding: 4px 10px; border-radius: 20px; border: 1px solid rgba(74,222,128,0.2); }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 1rem; margin-bottom: 1.8rem; }}
        .card {{ background: var(--card-inner); border: 1px solid var(--border); border-radius: 14px; padding: 1rem; }}
        .label {{ font-size: 0.8rem; color: var(--text-muted); margin-bottom: 4px; }}
        .value {{ font-size: 0.95rem; font-weight: 700; color: var(--accent); word-break: break-all; }}
        .buttons {{ display: flex; flex-wrap: wrap; gap: 0.8rem; margin-bottom: 1.5rem; }}
        .btn {{ flex: 1; min-width: 190px; padding: 12px 16px; border-radius: 12px; border: none; font-weight: 700; cursor: pointer; text-align: center; font-size: 0.88rem; transition: all 0.2s; }}
        .btn-blue {{ background: var(--btn-primary); color: #fff; }}
        .btn-blue:hover {{ background: var(--btn-hover); }}
        .btn-outline {{ background: transparent; border: 1px solid var(--border); color: var(--text-main); }}
        .btn-outline:hover {{ background: var(--card-inner); border-color: var(--accent); }}
        .console {{ background: var(--console-bg); border: 1px solid var(--border); border-radius: 14px; padding: 1.2rem; font-family: monospace; font-size: 0.85rem; color: #a5f3fc; direction: ltr; text-align: left; max-height: 250px; overflow-y: auto; white-space: pre-wrap; }}
        .footer {{ margin-top: 1.5rem; text-align: center; font-size: 0.78rem; color: var(--text-muted); }}
    </style>
</head>
<body>
    <div class="dashboard">
        <div class="top-bar">
            <div class="brand">🐍 Bale Bot 3.0 Python Relay Engine <span style="font-size:0.75rem; background:rgba(56,189,248,0.15); padding:3px 8px; border-radius:8px;">v{version}</span></div>
            <span class="status-pill">● پایتون آنلاین</span>
        </div>

        <div class="grid">
            <div class="card">
                <div class="label">🌐 آدرس ورکر کلودفلر (تشخیص خودکار)</div>
                <div class="value">{base_url}</div>
            </div>
            <div class="card">
                <div class="label">👤 شناسه ادمین بله</div>
                <div class="value">{admin}</div>
            </div>
            <div class="card">
                <div class="label">📦 مخزن متصل گیت‌هاب</div>
                <div class="value">{repo}</div>
            </div>
            <div class="card">
                <div class="label">⚡️ موتور ورکر</div>
                <div class="value">Cloudflare Python Native</div>
            </div>
        </div>

        <div class="buttons">
            <button class="btn btn-blue" onclick="setWebhook()">🔄 تنظیم مجدد وب‌هوک بله</button>
            <button class="btn btn-outline" onclick="fetchLogs()">📊 استعلام وضعیت وب‌هوک (JSON)</button>
        </div>

        <div class="label" style="margin-bottom: 6px;">📋 خروجی زنده سرورهای بله:</div>
        <pre class="console" id="logBox">> سیستم پایتونی فعال است. در حال بررسی خودکار وب‌هوک...</pre>

        <div class="footer">Cloudflare Python Runtime | Bale Bot 3.0 Full Python Edition</div>
    </div>

    <script>
        window.addEventListener('DOMContentLoaded', () => {{
            setWebhook();
        }});

        async function setWebhook() {{
            const box = document.getElementById('logBox');
            box.textContent = '> در حال ثبت خودکار Webhook در سرورهای بله...';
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
            box.textContent = '> در حال استعلام وضعیت وب‌هوک از بله...';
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
