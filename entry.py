from workers import WorkerEntrypoint, Response, fetch
import json
import re
from urllib.parse import urlparse

PANEL_UUID = "8b704153-4539-4420-b1c0-81688576adfb"


def get_env(env, key: str, default: str = "") -> str:
    val = getattr(env, key, None)
    return str(val).strip() if val is not None else default


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        parsed_url = urlparse(request.url)
        path = parsed_url.path.rstrip("/") or "/"
        base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"

        panel_prefix = f"/{PANEL_UUID}"
        bale_token = get_env(self.env, "BALE_BOT_TOKEN")

        # صفحه ریشه (/): امن و بدون افشای هیچ اطلاعات یا دکمه‌ای
        if path == "/":
            return Response(
                render_public_shield(),
                headers={"Content-Type": "text/html; charset=utf-8"},
            )

        # داشبورد اختصاصی پشت مسیر رندوم UUID
        if path == panel_prefix:
            return Response(
                render_dashboard(self.env, base_url, PANEL_UUID),
                headers={"Content-Type": "text/html; charset=utf-8"},
            )

        # API تنظیم وب‌هوک بله (فقط با کلید UUID)
        if path == f"{panel_prefix}/api/set-webhook":
            if not bale_token:
                return Response.json({"ok": False, "description": "BALE_BOT_TOKEN در تنظیمات ورکر ثبت نشده است"}, status=400)
            webhook_url = f"{base_url}/webhook"
            res = await fetch(
                f"https://tapi.bale.ai/bot{bale_token}/setWebhook",
                method="POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps({"url": webhook_url}),
            )
            data_text = await res.text()
            return Response(data_text, headers={"Content-Type": "application/json; charset=utf-8"})

        # API استعلام وضعیت وب‌هوک (فقط با کلید UUID)
        if path == f"{panel_prefix}/api/webhook-info":
            if not bale_token:
                return Response.json({"ok": False, "description": "BALE_BOT_TOKEN در تنظیمات ورکر ثبت نشده است"}, status=400)
            res = await fetch(f"https://tapi.bale.ai/bot{bale_token}/getWebhookInfo")
            data_text = await res.text()
            return Response(data_text, headers={"Content-Type": "application/json; charset=utf-8"})

        # دریافت پیام‌ها از وب‌هوک بله (POST /webhook)
        if path == "/webhook" and request.method == "POST":
            try:
                update = await request.json()
                if isinstance(update, dict):
                    await handle_bale_update(self.env, update, base_url)
            except Exception as ex:
                print(f"Webhook error: {ex}")
            return Response("OK", status=200)

        return Response("Not Found", status=404)


async def handle_bale_update(env, update: dict, base_url: str):
    # نادیده گرفتن پیام‌های کانال و ویرایش‌ها؛ فقط پیام مستقیم
    message = update.get("message")
    if not isinstance(message, dict):
        return

    chat = message.get("chat") or {}
    sender = message.get("from") or {}

    # فقط چت خصوصی مجاز است (در گروه یا کانال کار نمی‌کند)
    if chat.get("type") != "private":
        return

    admin_id = get_env(env, "ADMIN_CHAT_ID")
    chat_id = str(chat.get("id", "")).strip()
    sender_id = str(sender.get("id", "")).strip()

    if not admin_id or chat_id != admin_id or (sender_id and sender_id != admin_id):
        return

    text = (message.get("text") or "").strip()
    if not text:
        return

    repo = get_env(env, "GITHUB_REPO")
    gh_pat = get_env(env, "GITHUB_PAT")
    panel_url = f"{base_url}/{PANEL_UUID}"

    if text in ("/start", "منو", "شروع"):
        welcome = (
            "سلام رفیق! 👋 به کنترلر پایتونی بله بات ۳.۰ خوش آمدی 👑\n\n"
            "🐍 وضعیت ورکر: آنلاین و پایدار (Python Native)\n"
            f"📦 مخزن متصل: `{repo}`\n"
            f"🔐 پنل اختصاصی مدیریت:\n{panel_url}\n\n"
            "از دکمه‌های زیر استفاده کن یا دستور را مستقیماً همین‌جا بفرست:"
        )
        await send_bale_menu(env, chat_id, welcome)
        return

    if text == "📸 راهنمای اسکرین‌شات":
        help_msg = (
            "📸 **دستورهای تصویربرداری از وب (موتور ۳.۰):**\n\n"
            "• `بک-آپ-(https://example.com)`\n"
            "• `بک-آپ-(https://example.com(کل))`\n"
            "• `بک-آپ-(https://example.com)-(txt)-(کانال)`"
        )
        await send_bale_message(env, chat_id, help_msg)
        return

    if text == "📥 راهنمای دانلودر":
        help_msg = (
            "📥 **دستورهای دانلود فایل و استریم (موتور ۳.۰):**\n\n"
            "• `بک-آپ-دانلود-(https://site.com/file.apk)`\n"
            "• `بک-آپ-دانلود-(https://site.com/video.m3u8)-(txt)`\n"
            "• `بک-آپ-دانلود-(https://site.com/file.zip)-(کانال)`"
        )
        await send_bale_message(env, chat_id, help_msg)
        return

    if text == "🔄 وضعیت ورکر":
        status_msg = (
            "🟢 **ورکر پایتون کلودفلر کاملاً آنلاین و فعال است!**\n\n"
            f"🌐 دامنه: `{base_url}`\n"
            f"🔐 لینک پنل اختصاصی:\n{panel_url}"
        )
        await send_bale_message(env, chat_id, status_msg)
        return

    # نگاشت دکمه منو به دستور شناخته‌شده موتور اصلی
    dispatch_cmd = "تست5" if text in ("5-تست", "5 تست") else text

    is_command = bool(
        re.search(
            r"^(بک[\s\-\u200c]*آپ|تست[\s\-\u200c]*5|5[\s\-\u200c]*تست|تست[\s\-\u200c]*بله|اکشنز[\s\-\u200c]*پاک)",
            text,
        )
    )
    if not is_command:
        return

    if not (repo and gh_pat):
        await send_bale_message(
            env,
            chat_id,
            "⚠️ متغیرهای `GITHUB_REPO` یا `GITHUB_PAT` در پنل کلودفلر تنظیم نشده‌اند.",
        )
        return

    await send_bale_message(
        env,
        chat_id,
        "🚀 **دستور دریافت شد رفیق!**\nدر حال روشن کردن موتور پردازش در GitHub Actions...",
    )

    gh_res = await fetch(
        f"https://api.github.com/repos/{repo}/actions/workflows/bale_bot.yml/dispatches",
        method="POST",
        headers={
            "Authorization": f"Bearer {gh_pat}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "Bale-Bot-3.0-Python-Relay",
            "Content-Type": "application/json",
        },
        body=json.dumps({"ref": "main", "inputs": {"manual_command": dispatch_cmd}}),
    )

    if gh_res.status == 204:
        await send_bale_message(
            env,
            chat_id,
            "✅ **موتور پایتون گیت‌هاب اکشنز استارت خورد!**\nخروجی و گزارش نهایی مستقیم همین‌جا (یا کانال) برایت ارسال می‌شود.",
        )
    else:
        err_text = await gh_res.text()
        await send_bale_message(
            env,
            chat_id,
            f"❌ **خطا در ارتباط با گیت‌هاب (HTTP {gh_res.status}):**\n`{err_text[:200]}`\n💡 اعتبار توکن `GITHUB_PAT` را در کلودفلر بررسی کنید.",
        )


async def send_bale_message(env, chat_id: str, text: str):
    bale_token = get_env(env, "BALE_BOT_TOKEN")
    await fetch(
        f"https://tapi.bale.ai/bot{bale_token}/sendMessage",
        method="POST",
        headers={"Content-Type": "application/json"},
        body=json.dumps({"chat_id": chat_id, "text": text}),
    )


async def send_bale_menu(env, chat_id: str, text: str):
    bale_token = get_env(env, "BALE_BOT_TOKEN")
    keyboard = {
        "keyboard": [
            [{"text": "📸 راهنمای اسکرین‌شات"}, {"text": "📥 راهنمای دانلودر"}],
            [{"text": "5-تست"}, {"text": "اکشنز-پاک"}],
            [{"text": "🔄 وضعیت ورکر"}],
        ],
        "resize_keyboard": True,
    }
    await fetch(
        f"https://tapi.bale.ai/bot{bale_token}/sendMessage",
        method="POST",
        headers={"Content-Type": "application/json"},
        body=json.dumps({"chat_id": chat_id, "text": text, "reply_markup": keyboard}),
    )


def render_public_shield() -> str:
    return """<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Bale Bot 3.0 Edge</title>
    <style>
        body { background:#060911; color:#94a3b8; font-family:system-ui,Tahoma,sans-serif; display:flex; align-items:center; justify-content:center; min-height:100vh; margin:0; }
        .box { background:#0f172a; border:1px solid #1e293b; padding:1.5rem 2.2rem; border-radius:16px; text-align:center; }
        h2 { color:#38bdf8; margin:0 0 0.5rem; font-size:1.1rem; }
        p { margin:0; font-size:0.85rem; }
    </style>
</head>
<body>
    <div class="box">
        <h2>🐍 Bale Bot 3.0 Python Edge</h2>
        <p>سرویس فعال است. برای دسترسی به داشبورد از لینک اختصاصی خود استفاده کنید.</p>
    </div>
</body>
</html>"""


def render_dashboard(env, base_url: str, panel_uuid: str) -> str:
    version = get_env(env, "VERSION", "3.0")
    repo = get_env(env, "GITHUB_REPO", "تنظیم‌نشده در کلودفلر")
    admin = get_env(env, "ADMIN_CHAT_ID", "تنظیم‌نشده")
    panel_full_url = f"{base_url}/{panel_uuid}"
    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl" data-theme="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>پنل مدیریت بله بات v{version}</title>
    <style>
        :root {{
            --bg: #050811;
            --card-bg: #0d1424;
            --card-inner: #131d33;
            --text-main: #f8fafc;
            --text-muted: #94a3b8;
            --accent: #38bdf8;
            --accent-soft: rgba(56, 189, 248, 0.12);
            --border: #1e293b;
            --btn-primary: linear-gradient(135deg, #0284c7, #2563eb);
            --console-bg: #03060d;
        }}
        [data-theme="light"] {{
            --bg: #f1f5f9;
            --card-bg: #ffffff;
            --card-inner: #f8fafc;
            --text-main: #0f172a;
            --text-muted: #64748b;
            --accent: #0284c7;
            --accent-soft: rgba(2, 132, 199, 0.1);
            --border: #cbd5e1;
            --console-bg: #0f172a;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Tahoma, sans-serif; }}
        body {{ background: var(--bg); color: var(--text-main); min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 1.5rem; }}
        .dashboard {{ width: 100%; max-width: 820px; background: var(--card-bg); border: 1px solid var(--border); border-radius: 24px; padding: 2rem; box-shadow: 0 20px 60px rgba(0,0,0,0.55); }}
        .top-bar {{ display: flex; flex-wrap: wrap; gap: 1rem; justify-content: space-between; align-items: center; margin-bottom: 1.6rem; border-bottom: 1px solid var(--border); padding-bottom: 1.2rem; }}
        .brand {{ display: flex; align-items: center; gap: 10px; font-size: 1.25rem; font-weight: 800; color: var(--accent); }}
        .badge {{ font-size: 0.75rem; background: var(--accent-soft); color: var(--accent); padding: 4px 10px; border-radius: 20px; border: 1px solid rgba(56,189,248,0.25); }}
        .top-actions {{ display: flex; align-items: center; gap: 8px; }}
        .status-pill {{ font-size: 0.82rem; color: #4ade80; background: rgba(74,222,128,0.1); padding: 6px 12px; border-radius: 20px; border: 1px solid rgba(74,222,128,0.25); font-weight: 600; }}
        .theme-btn {{ background: var(--card-inner); border: 1px solid var(--border); color: var(--text-main); padding: 6px 12px; border-radius: 20px; cursor: pointer; font-size: 0.82rem; }}
        .secret-banner {{ background: var(--accent-soft); border: 1px dashed var(--accent); border-radius: 14px; padding: 0.9rem 1.1rem; margin-bottom: 1.4rem; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }}
        .secret-url {{ font-family: monospace; font-size: 0.85rem; color: var(--accent); direction: ltr; word-break: break-all; }}
        .copy-btn {{ background: var(--card-bg); color: var(--text-main); border: 1px solid var(--border); padding: 6px 12px; border-radius: 10px; cursor: pointer; font-size: 0.8rem; font-weight: 600; }}
        .grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem; margin-bottom: 1.6rem; }}
        @media (max-width: 640px) {{ .grid {{ grid-template-columns: 1fr; }} }}
        .card {{ background: var(--card-inner); border: 1px solid var(--border); border-radius: 16px; padding: 1.1rem; }}
        .label {{ font-size: 0.8rem; color: var(--text-muted); margin-bottom: 6px; }}
        .value {{ font-size: 0.95rem; font-weight: 700; color: var(--accent); word-break: break-all; direction: ltr; text-align: right; }}
        .value-rtl {{ direction: rtl; }}
        .buttons {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.9rem; margin-bottom: 1.5rem; }}
        @media (max-width: 640px) {{ .buttons {{ grid-template-columns: 1fr; }} }}
        .btn {{ padding: 13px 18px; border-radius: 14px; border: none; font-weight: 700; cursor: pointer; text-align: center; font-size: 0.9rem; transition: transform 0.15s, opacity 0.2s; }}
        .btn:hover {{ transform: translateY(-1px); opacity: 0.95; }}
        .btn-blue {{ background: var(--btn-primary); color: #fff; box-shadow: 0 4px 14px rgba(2,132,199,0.35); }}
        .btn-outline {{ background: var(--card-inner); border: 1px solid var(--border); color: var(--text-main); }}
        .console {{ background: var(--console-bg); border: 1px solid var(--border); border-radius: 16px; padding: 1.2rem; font-family: monospace; font-size: 0.85rem; color: #a5f3fc; direction: ltr; text-align: left; max-height: 240px; overflow-y: auto; white-space: pre-wrap; }}
        .footer {{ margin-top: 1.5rem; text-align: center; font-size: 0.78rem; color: var(--text-muted); }}
    </style>
</head>
<body>
    <div class="dashboard">
        <div class="top-bar">
            <div class="brand">
                <span>🐍 Bale Bot Python Relay</span>
                <span class="badge">v{version}</span>
            </div>
            <div class="top-actions">
                <span class="status-pill">● پایتون آنلاین</span>
                <button class="theme-btn" onclick="toggleTheme()">🌓 تغییر تم</button>
            </div>
        </div>

        <div class="secret-banner">
            <div>
                <div class="label" style="margin-bottom:2px;">🔐 لینک اختصاصی و محافظت‌شده پنل (UUID):</div>
                <div class="secret-url" id="panelUrl">{panel_full_url}</div>
            </div>
            <button class="copy-btn" onclick="copyPanelUrl()">📋 کپی لینک</button>
        </div>

        <div class="grid">
            <div class="card">
                <div class="label">🌐 آدرس ورکر کلودفلر</div>
                <div class="value">{base_url}</div>
            </div>
            <div class="card">
                <div class="label">📦 مخزن متصل گیت‌هاب</div>
                <div class="value">{repo}</div>
            </div>
            <div class="card">
                <div class="label">👤 شناسه ادمین چت خصوصی</div>
                <div class="value">{admin}</div>
            </div>
            <div class="card">
                <div class="label">⚡ هسته پردازش رله</div>
                <div class="value value-rtl">Cloudflare Native Python</div>
            </div>
        </div>

        <div class="buttons">
            <button class="btn btn-blue" onclick="setWebhook()">🔄 تنظیم و همگام‌سازی وب‌هوک بله</button>
            <button class="btn btn-outline" onclick="fetchLogs()">📊 استعلام زنده وضعیت وب‌هوک (JSON)</button>
        </div>

        <div class="label" style="margin-bottom: 6px;">📋 خروجی زنده وب‌سرویس بله (Bale Bot API):</div>
        <pre class="console" id="logBox">> در حال اتصال و تنظیم خودکار وب‌هوک...</pre>

        <div class="footer">Cloudflare Python Runtime • Secure UUID Panel • Bale Bot {version}</div>
    </div>

    <script>
        const API_BASE = "/{panel_uuid}/api";

        function toggleTheme() {{
            const cur = document.documentElement.getAttribute('data-theme');
            const next = cur === 'dark' ? 'light' : 'dark';
            document.documentElement.setAttribute('data-theme', next);
            localStorage.setItem('bale_theme', next);
        }}
        document.documentElement.setAttribute('data-theme', localStorage.getItem('bale_theme') || 'dark');

        function copyPanelUrl() {{
            navigator.clipboard.writeText(document.getElementById('panelUrl').textContent);
            alert('آدرس اختصاصی پنل کپی شد!');
        }}

        window.addEventListener('DOMContentLoaded', () => {{
            setWebhook();
        }});

        async function setWebhook() {{
            const box = document.getElementById('logBox');
            box.textContent = '> در حال ثبت خودکار Webhook در سرورهای بله...';
            try {{
                const res = await fetch(API_BASE + '/set-webhook');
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
                const res = await fetch(API_BASE + '/webhook-info');
                const data = await res.json();
                box.textContent = JSON.stringify(data, null, 2);
            }} catch(e) {{
                box.textContent = JSON.stringify({{"error": String(e)}}, null, 2);
            }}
        }}
    </script>
</body>
</html>"""
