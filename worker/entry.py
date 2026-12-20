import json
import re
from urllib.parse import urlparse
from workers import WorkerEntrypoint, Response, fetch

VERSION = "3.0"

class Default(WorkerEntrypoint):
    async def fetch(self, request):
        parsed_url = urlparse(request.url)
        path = parsed_url.path.rstrip("/")
        base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"

        # دریافت متغیرها
        token = str(getattr(self.env, "BALE_BOT_TOKEN", "")).strip()
        allowed_chat_id = str(getattr(self.env, "ALLOWED_CHAT_ID", "744546195")).strip()
        gh_repo = str(getattr(self.env, "GITHUB_REPO", "")).strip()
        gh_pat = str(getattr(self.env, "GITHUB_PAT", "")).strip()
        workflow_file = str(getattr(self.env, "WORKFLOW_FILE", "bale_bot.yml")).strip()

        # -------------------------------------------------------------
        # ۱. مسیر وب‌هوک بله (دریافت پیام‌ها از پیام‌رسان بله)
        # -------------------------------------------------------------
        if path == "/webhook" and request.method == "POST":
            return await self.handle_bale_webhook(request, token, allowed_chat_id, gh_repo, gh_pat, workflow_file)

        # -------------------------------------------------------------
        # ۲. API تنظیم مجدد وب‌هوک بله
        # -------------------------------------------------------------
        if path == "/api/set-webhook":
            webhook_url = f"{base_url}/webhook"
            res = await self.bale_api_call(token, "setWebhook", {"url": webhook_url})
            return Response(json.dumps(res, ensure_ascii=False), headers={"Content-Type": "application/json; charset=utf-8"})

        # -------------------------------------------------------------
        # ۳. API استعلام زنده وضعیت وب‌هوک و ربات بله
        # -------------------------------------------------------------
        if path == "/api/webhook-info":
            me_info = await self.bale_api_call(token, "getMe")
            wh_info = await self.bale_api_call(token, "getWebhookInfo")
            combined = {
                "bot_info": me_info,
                "webhook_info": wh_info,
                "relay_status": "Active & Connected to GitHub Actions"
            }
            return Response(json.dumps(combined, ensure_ascii=False), headers={"Content-Type": "application/json; charset=utf-8"})

        # -------------------------------------------------------------
        # ۴. API حذف وب‌هوک (برای زمان‌هایی که خواستی موقت غیرفعالش کنی)
        # -------------------------------------------------------------
        if path == "/api/delete-webhook":
            res = await self.bale_api_call(token, "deleteWebhook")
            return Response(json.dumps(res, ensure_ascii=False), headers={"Content-Type": "application/json; charset=utf-8"})

        # -------------------------------------------------------------
        # ۵. داشبورد مدیریتی وب (صفحه اصلی)
        # -------------------------------------------------------------
        return Response(self.render_dashboard(base_url, allowed_chat_id, gh_repo), headers={"Content-Type": "text/html; charset=utf-8"})

    # =========================================================================
    # پردازش هوشمند پیام‌های بله
    # =========================================================================
    async def handle_bale_webhook(self, request, token, allowed_id, repo, pat, workflow):
        try:
            body_txt = await request.text()
            data = json.loads(body_txt)
        except Exception:
            return Response("Bad Request", status=400)

        msg = data.get("message") or data.get("edited_message") or {}
        chat = msg.get("chat") or {}
        sender_id = str(chat.get("id", "")).strip()
        text = str(msg.get("text", "")).strip()

        # امنیت: فقط خود شما اجازه دسترسی دارید
        if not sender_id or (allowed_id and sender_id != allowed_id):
            return Response("Unauthorized", status=200)

        # راهنمای شروع کار (/start)
        if text in ("/start", "شروع", "راهنما", "/help"):
            guide = (
                "👑 **به پنل مدیریت بله بات نسخه ۳.۰ خوش آمدید رفیق!**\n"
                "────────────────────\n"
                "دستور خود را دقیقاً با همان فرمت‌های دلخواه بفرستید تا فوراً اکشنز اجرا شود:\n\n"
                "📸 **اسکرین‌شات تمام‌صفحه:**\n"
                "• `بک-آپ-(https://example.com)`\n"
                "• `بک-آپ-(https://example.com)-(txt)`\n"
                "• `بک-آپ-(https://example.com)-(کانال)`\n"
                "• `بک-آپ-(https://example.com(کل))-(txt)-(کانال)`\n\n"
                "📥 **دانلودر پیشرفته و ویدیو (تا ۵۰ گیگ):**\n"
                "• `بک-آپ-دانلود-(https://example.com/file.zip)`\n"
                "• `بک-آپ-دانلود-(https://example.com/video.m3u8)-(mp4)`\n"
                "• `بک-آپ-دانلود-(https://example.com/file.zip)-(txt)-(کانال)`\n\n"
                "⚙️ **دستورات سیستم:**\n"
                "• `تست5` | `تست-بله` | `اکشنز-پاک`\n"
                "────────────────────\n"
                "💡 هر دستوری بفرستی، ورکر سریع اکشنز رو بیدار می‌کنه!"
            )
            await self.send_bale_message(token, sender_id, guide)
            return Response("OK", status=200)

        # بررسی فرمت‌های اجرایی
        is_backup = text.startswith("بک-آپ-(") or text.startswith("بک-آپ (")
        is_dl = text.startswith("بک-آپ-دانلود-(") or text.startswith("بک-آپ-دانلود (")
        is_sys = text in ("تست5", "تست-بله", "اکشنز-پاک", "شناسه-چت-بله", "شناسه-کانال-بله")

        if is_backup or is_dl or is_sys:
            # پاسخ فوری به چت بله
            await self.send_bale_message(
                token, sender_id,
                f"⚡️ **دستور دریافت شد رفیق!**\n\n"
                f"📝 فرمان: `{text[:100]}`\n"
                f"🚀 در حال ارسال درخواست به GitHub Actions... موتور کار را شروع کرد!"
            )

            # ارسال به GitHub Actions (workflow_dispatch)
            ok, err_msg = await self.trigger_github(pat, repo, workflow, text)
            if not ok:
                await self.send_bale_message(
                    token, sender_id,
                    f"❌ **خطا در اتصال به گیت‌هاب:**\n`{err_msg}`\nلطفاً متغیر GITHUB_PAT یا ریپازیتوری را در تنظیمات ورکر بررسی کنید."
                )
            return Response("OK", status=200)

        # اگر دستور نامعتبر بود
        await self.send_bale_message(
            token, sender_id,
            "⚠️ دستور ناشناخته است. برای مشاهده لیست دستورات، پیام `/start` را بفرستید."
        )
        return Response("OK", status=200)

    # ارتباط با وب‌سرویس بله
    async def bale_api_call(self, token: str, method: str, payload: dict | None = None):
        url = f"https://tapi.bale.ai/bot{token}/{method}"
        headers = {"Content-Type": "application/json"}
        try:
            res = await fetch(url, method="POST", headers=headers, body=json.dumps(payload or {}))
            return await res.json()
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ارسال پیام متنی به بله
    async def send_bale_message(self, token: str, chat_id: str, text: str):
        await self.bale_api_call(token, "sendMessage", {"chat_id": chat_id, "text": text})

    # راه‌اندازی ورک‌فلو گیت‌هاب
    async def trigger_github(self, pat: str, repo: str, workflow: str, command: str) -> tuple[bool, str]:
        url = f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches"
        payload = json.dumps({
            "ref": "main",
            "inputs": {
                "manual_command": command
            }
        })
        headers = {
            "Authorization": f"Bearer {pat}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Bale-Bot-3.0-Worker",
            "Content-Type": "application/json"
        }
        res = await fetch(url, method="POST", headers=headers, body=payload)
        if res.status == 204:
            return True, ""
        txt = await res.text()
        return False, f"HTTP {res.status}: {txt}"

    # =========================================================================
    # رابط کاربری وب (داشبورد مدیریتی)
    # =========================================================================
    def render_dashboard(self, base_url: str, admin_id: str, repo: str) -> str:
        return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl" data-theme="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>داشبورد مدیریتی بله بات v{VERSION}</title>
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
            --btn-danger: #ef4444;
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
            --btn-danger: #dc2626;
            --console-bg: #1e293b;
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Tahoma, sans-serif; }}
        body {{ background: var(--bg); color: var(--text-main); min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 1.5rem; }}
        .dashboard {{ width: 100%; max-width: 860px; background: var(--card-bg); border: 1px solid var(--border); border-radius: 20px; padding: 2rem; box-shadow: 0 10px 40px rgba(0,0,0,0.5); }}
        .top-bar {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.8rem; border-bottom: 1px solid var(--border); padding-bottom: 1rem; }}
        .brand {{ font-size: 1.3rem; font-weight: 800; color: var(--accent); }}
        .theme-toggle {{ background: var(--card-inner); border: 1px solid var(--border); color: var(--text-main); padding: 8px 14px; border-radius: 12px; cursor: pointer; font-size: 0.85rem; }}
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
        .btn-danger {{ background: transparent; border: 1px solid var(--btn-danger); color: var(--btn-danger); }}
        .btn-danger:hover {{ background: var(--btn-danger); color: #fff; }}
        .console-wrap {{ position: relative; }}
        .console {{ background: var(--console-bg); border: 1px solid var(--border); border-radius: 14px; padding: 1.2rem; font-family: 'Courier New', monospace; font-size: 0.85rem; color: #a5f3fc; direction: ltr; text-align: left; max-height: 250px; overflow-y: auto; white-space: pre-wrap; }}
        .footer {{ margin-top: 1.5rem; text-align: center; font-size: 0.78rem; color: var(--text-muted); }}
    </style>
</head>
<body>
    <div class="dashboard">
        <div class="top-bar">
            <div class="brand">👑 Bale Bot 3.0 Relay Engine <span style="font-size:0.75rem; background:rgba(56,189,248,0.15); padding:3px 8px; border-radius:8px;">v{VERSION}</span></div>
            <button class="theme-toggle" onclick="toggleTheme()" id="themeBtn">🌓 تغییر حالت تم</button>
        </div>

        <div class="grid">
            <div class="card">
                <div class="label">🌐 آدرس ورکر کلودفلر (واسطه)</div>
                <div class="value">{base_url}</div>
            </div>
            <div class="card">
                <div class="label">👤 شناسه مجاز ادمین (چت بله)</div>
                <div class="value">{admin_id}</div>
            </div>
            <div class="card">
                <div class="label">📦 مخزن متصل گیت‌هاب</div>
                <div class="value">{repo or "هنوز تنظیم نشده"}</div>
            </div>
            <div class="card">
                <div class="label">⚡️ وضعیت پل ارتباطی</div>
                <div class="value">دوکاره (بله چت + گیت‌هاب)</div>
            </div>
        </div>

        <div class="buttons">
            <button class="btn btn-blue" onclick="setWebhook()">🔄 راه‌اندازی و ست وب‌هوک بله</button>
            <button class="btn btn-outline" onclick="fetchLogs()">📊 استعلام زنده وضعیت ربات (JSON)</button>
            <button class="btn btn-danger" onclick="deleteWebhook()">🗑 حذف وب‌هوک (سوئیچ به دستی)</button>
        </div>

        <div class="label" style="margin-bottom: 6px;">📋 خروجی زنده لاگ و وضعیت وب‌سرویس بله (JSON Output):</div>
        <div class="console-wrap">
            <pre class="console" id="logBox">// سیستم فعال است. برای بررسی ارتباط روی دکمه استعلام کلیک کنید...</pre>
        </div>

        <div class="footer">Cloudflare Workers Python Runtime | Bale Bot 3.0 Hybrid Engine</div>
    </div>

    <script>
        function toggleTheme() {{
            const cur = document.documentElement.getAttribute('data-theme');
            const target = cur === 'dark' ? 'light' : 'dark';
            document.documentElement.setAttribute('data-theme', target);
            localStorage.setItem('bale_theme', target);
        }}
        const savedTheme = localStorage.getItem('bale_theme') || 'dark';
        document.documentElement.setAttribute('data-theme', savedTheme);

        async function setWebhook() {{
            const box = document.getElementById('logBox');
            box.textContent = '> در حال ارسال درخواست ست کردن Webhook به سرورهای بله...';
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
            box.textContent = '> در حال استعلام وضعیت ربات و وب‌هوک از بله...';
            try {{
                const res = await fetch('/api/webhook-info');
                const data = await res.json();
                box.textContent = JSON.stringify(data, null, 2);
            }} catch(e) {{
                box.textContent = JSON.stringify({{"error": String(e)}}, null, 2);
            }}
        }}

        async function deleteWebhook() {{
            const box = document.getElementById('logBox');
            box.textContent = '> در حال حذف وب‌هوک از بله...';
            try {{
                const res = await fetch('/api/delete-webhook');
                const data = await res.json();
                box.textContent = JSON.stringify(data, null, 2);
            }} catch(e) {{
                box.textContent = JSON.stringify({{"error": String(e)}}, null, 2);
            }}
        }}
    </script>
</body>
</html>"""
