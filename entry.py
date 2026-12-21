"""
Bale Bot 3.0 - Resilient & Standard Bale Webhook Relay
کاملاً منطبق بر مستندات رسمی بله (docs.bale.ai) و ران‌تایم کلودفلر
بدون قطعی، بدون گیر کردن، همراه با مدیریت صف و پاسخ پایدار
"""

from workers import WorkerEntrypoint, Response, fetch
import json
import re
from urllib.parse import urlparse
import asyncio


def get_var(env, key: str, default: str = "") -> str:
    val = getattr(env, key, None)
    return str(val).strip() if val is not None else default


def clean_str(text: str) -> str:
    cleaned = re.sub(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", str(text or ""))
    return cleaned.replace("\xa0", " ").strip()


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        parsed_url = urlparse(request.url)
        path = parsed_url.path.rstrip("/") or "/"

        base_url = get_var(self.env, "WORKER_URL") or f"{parsed_url.scheme}://{parsed_url.netloc}"
        panel_uuid = get_var(self.env, "PANEL_UUID", "8f3b4e12-c7a5-4921-96d8-e32a67cb91f4")
        panel_prefix = f"/{panel_uuid}"
        bale_token = get_var(self.env, "BALE_BOT_TOKEN")
        admin_chat_id = get_var(self.env, "ADMIN_CHAT_ID")

        # ۱. صفحه استتار ریشه
        if path == "/":
            return Response(
                render_public_shield(),
                headers={"Content-Type": "text/html; charset=utf-8"},
            )

        # ۲. داشبورد وب مدیریت
        if path == panel_prefix:
            return Response(
                render_dashboard(self.env, base_url, panel_uuid),
                headers={"Content-Type": "text/html; charset=utf-8"},
            )

        # ۳. وب‌سرویس تنظیم خودکار وب‌هوک در بله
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
                    "🟢 **وب‌هوک بله بات با موفقیت روی سرور تنظیم و فعال شد!**\n"
                    "━━━━━━━━━━━━━━━━━━━━\n"
                    f"🌐 دامنه ورکر: `{base_url}`\n"
                    f"🔐 لینک پنل اختصاصی:\n{base_url}/{panel_uuid}\n\n"
                    "✨ آماده دریافت دستورات اسکرین‌شات و دانلود با نهایت پایداری."
                )
                await send_bale_message(self.env, admin_chat_id, notify)

            return Response.json(data)

        # ۴. وب‌سرویس استعلام وضعیت وب‌هوک
        if path == f"{panel_prefix}/api/webhook-info":
            if not bale_token:
                return Response.json({"ok": False, "description": "BALE_BOT_TOKEN یافت نشد."}, status=400)
            res = await fetch(f"https://tapi.bale.ai/bot{bale_token}/getWebhookInfo")
            data = await res.json()
            return Response.json(data)

        # ۵. دریافت وب‌هوک از سرورهای بله (POST /webhook)
        # طبق docs.bale.ai: پردازش در پس‌زمینه و بازگرداندن فوری 200 جهت جلوگیری از قفل شدن وب‌هوک
        if path == "/webhook" and request.method == "POST":
            try:
                update = await request.json()
                if isinstance(update, dict):
                    # استفاده از waitUntil برای تضمین اتمام پردازش بدون معطل کردن بله
                    self.ctx.waitUntil(handle_bale_update(self.env, update, base_url, panel_uuid))
            except Exception as ex:
                print(f"Bale Webhook parsing error: {ex}")

            # پاسخ فوری به سرورهای بله در کمتر از ۵۰ میلی‌ثانیه
            return Response("OK", status=200)

        return Response("Not Found", status=404)


# ==============================================================================
# موتور پردازش هوشمند پیام‌ها و مدیریت پاسخ‌ها
# ==============================================================================
async def handle_bale_update(env, update: dict, base_url: str, panel_uuid: str):
    message = update.get("message")
    if not isinstance(message, dict):
        return

    chat = message.get("chat") or {}
    sender = message.get("from") or {}

    admin_chat_id = get_var(env, "ADMIN_CHAT_ID")
    chat_id = str(chat.get("id", "")).strip()
    sender_id = str(sender.get("id", "")).strip()

    # فیلتر امنیتی: احراز هویت دقیق ادمین بر اساس شناسه چت
    if not admin_chat_id or (chat_id != admin_chat_id and sender_id != admin_chat_id):
        return

    raw_text = (message.get("text") or "").strip()
    if not raw_text:
        return

    text = clean_str(raw_text)
    panel_url = f"{base_url}/{panel_uuid}"
    repo = get_var(env, "GITHUB_REPO")
    gh_pat = get_var(env, "GITHUB_PAT")
    workflow = get_var(env, "WORKFLOW_FILE", "bale_bot.yml")
    branch = get_var(env, "GIT_BRANCH", "main")

    # ۱. منوی استارت و خوش‌آمدگویی
    if text in ("/start", "منو", "شروع", "سلام"):
        welcome = (
            "سلام رفیق! 👋 به ربات همه‌منظوره **بله بات ۳.۰** خوش آمدی 👑\n\n"
            "🟢 **وضعیت هسته ورکر:** آنلاین، پایدار و استاندارد (Python Native)\n"
            f"📦 **مخزن فعال:** `{repo}`\n"
            f"🔐 **داشبورد ورکر:**\n{panel_url}\n\n"
            "دستور مورد نظرت را ارسال کن یا از کلیدهای زیر استفاده کن:"
        )
        await send_bale_menu(env, chat_id, welcome)
        return

    # ۲. راهنمای اسکرین‌شات
    if "اسکرین" in text:
        help_msg = (
            "📸 **راهنمای جامع تصویربرداری (موتور ۳.۰):**\n"
            "────────────────────\n"
            "• **اسکرین‌شات استاندارد تمام‌صفحه:**\n"
            "`بک-آپ-(https://example.com)`\n\n"
            "• **خزش هوشمند تمام مقالات:**\n"
            "`بک-آپ-(https://example.com(کل))`\n\n"
            "• **تغییر پسوند خروجی:**\n"
            "`بک-آپ-(https://example.com)-(txt)`\n\n"
            "• **ارسال مستقیم به کانال:**\n"
            "`بک-آپ-(https://example.com)-(کانال)`"
        )
        await send_bale_message(env, chat_id, help_msg)
        return

    # ۳. راهنمای دانلودر
    if "دانلود" in text:
        help_msg = (
            "📥 **راهنمای جامع دانلود فایل و استریم (موتور ۳.۰):**\n"
            "────────────────────\n"
            "• **دانلود فایل معمولی (تا ۵۰ گیگ با پارت‌های ۴۰ مگابایتی):**\n"
            "`بک-آپ-دانلود-(https://site.com/file.zip)`\n\n"
            "• **دانلود مستقیم استریم‌های ویدیویی (m3u8):**\n"
            "`بک-آپ-دانلود-(https://site.com/video.m3u8)`\n\n"
            "• **دانلود و ارسال به کانال بله:**\n"
            "`بک-آپ-دانلود-(https://site.com/file.apk)-(کانال)`\n\n"
            "• **تغییر پسوند پارت‌ها جهت عدم بلاک فایل:**\n"
            "`بک-آپ-دانلود-(https://site.com/file.zip)-(txt)`"
        )
        await send_bale_message(env, chat_id, help_msg)
        return

    # ۴. لیست دستورات
    if "دستورات" in text or "لیست" in text:
        full_help = (
            "📋 **فهرست کامل دستورات قابل کپی:**\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "• `بک-آپ-(https://example.com)`\n"
            "• `بک-آپ-(https://example.com(کل))`\n"
            "• `بک-آپ-دانلود-(https://site.com/file.zip)`\n"
            "• `بک-آپ-دانلود-(https://site.com/video.m3u8)`\n"
            "• `5-تست` : سنجش تاخیر و پایداری شبکه با ۵ پکت\n"
            "• `اکشنز-پاک` : پاک‌سازی اجراهای قبلی اکشنز"
        )
        await send_bale_message(env, chat_id, full_help)
        return

    # ۵. وضعیت ورکر
    if "وضعیت" in text:
        status_msg = (
            "🟢 **ورکر کلودفلر کاملاً آنلاین و متصل است!**\n\n"
            f"🌐 دامنه ورکر: `{base_url}`\n"
            f"📦 مخزن اجرایی: `{repo}`\n"
            f"🔐 پنل مدیریت اختصاصی:\n{panel_url}"
        )
        await send_bale_message(env, chat_id, status_msg)
        return

    # ۶. شوک ورکر و تازه‌سازی وب‌هوک
    if "شوک" in text:
        wh_url = f"{base_url}/webhook"
        token = get_var(env, "BALE_BOT_TOKEN")
        try:
            res = await fetch(
                f"https://tapi.bale.ai/bot{token}/setWebhook",
                method="POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps({"url": wh_url}),
            )
            d = await res.json()
            if d.get("ok"):
                await send_bale_message(env, chat_id, f"⚡ **وب‌هوک با موفقیت رفرش شد!**\n🔗 آدرس وب‌هوک:\n`{wh_url}`")
            else:
                await send_bale_message(env, chat_id, f"❌ خطا در رفرش وب‌هوک: {d.get('description')}")
        except Exception as e:
            await send_bale_message(env, chat_id, f"❌ خطای اتصال بله: {e}")
        return

    # تشخیص دستور ارسالی به موتور گیت‌هاب اکشنز
    dispatch_cmd = text
    if "5-تست" in text or "تست5" in text or "پینگ" in text:
        dispatch_cmd = "5-تست"
    elif "اکشنز-پاک" in text or "پاک‌سازی" in text:
        dispatch_cmd = "اکشنز-پاک"

    # اعتبارسنجی الگوهای دستوری مجاز
    is_valid = bool(
        re.search(
            r"^(بک[\s\-\u200c]*آپ|تست[\s\-\u200c]*5|5[\s\-\u200c]*تست|تست[\s\-\u200c]*بله|اکشنز[\s\-\u200c]*پاک|شناسه[\s\-\u200c]*چت|شناسه[\s\-\u200c]*کانال)",
            dispatch_cmd,
        )
    )
    if not is_valid:
        await send_bale_message(
            env,
            chat_id,
            "⚠️ این دستور در سیستم تعریف نشده است.\nبرای دیدن دستورات معتبر، گزینه **«⚡ لیست کامل دستورات»** را انتخاب کنید.",
        )
        return

    if not repo or not gh_pat:
        await send_bale_message(env, chat_id, "⚠️ تنظیمات GITHUB_REPO یا GITHUB_PAT در ورکر ثبت نشده است.")
        return

    # ==============================================================================
    # 🛡️ کنترل هوشمند صف اکشنز (جلوگیری از قفل شدن و درخواست‌های تکراری)
    # ==============================================================================
    if dispatch_cmd != "اکشنز-پاک":
        try:
            check_res = await fetch(
                f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/runs?status=in_progress",
                headers={
                    "Authorization": f"Bearer {gh_pat}",
                    "Accept": "application/vnd.github+json",
                    "User-Agent": "Bale-Bot-3.0-Python-Relay",
                },
            )
            if check_res.status == 200:
                check_data = await check_res.json()
                active_runs = check_data.get("workflow_runs", [])
                if active_runs:
                    run_num = active_runs[0].get("run_number")
                    await send_bale_message(
                        env,
                        chat_id,
                        f"⏳ **موتور در حال حاضر مشغول است!**\n\n"
                        f"⚙️ اجرای شماره **#{run_num}** هم‌اکنون در حال پردازش است.\n"
                        "لطفاً تا اتمام آن صبور باشید و دستور پشت‌سرهم نزنید.\n"
                        "💡 برای پاک‌کردن صف می‌توانید از دکمه **«🧹 پاک‌سازی تاریخچه»** استفاده کنید.",
                    )
                    return
        except Exception as e:
            print(f"Error checking active runs: {e}")

    # ارسال اعلان شروع پردازش
    await send_bale_message(
        env,
        chat_id,
        "🚀 **دستور تایید شد!**\nدر حال ارسال به GitHub Actions و روشن کردن موتور اصلی...",
    )

    # راه‌اندازی موتور گیت‌هاب اکشنز
    try:
        gh_res = await fetch(
            f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches",
            method="POST",
            headers={
                "Authorization": f"Bearer {gh_pat}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "Bale-Bot-3.0-Python-Relay",
                "Content-Type": "application/json",
            },
            body=json.dumps({"ref": branch, "inputs": {"manual_command": dispatch_cmd}}),
        )

        if gh_res.status == 204:
            await send_bale_message(
                env,
                chat_id,
                "✅ **موتور اکشنز با موفقیت روشن شد!**\nنتایج نهایی مستقیماً از طریق اکشنز به پیوی شما ارسال خواهد شد.",
            )
        else:
            err_txt = await gh_res.text()
            await send_bale_message(
                env,
                chat_id,
                f"❌ خطا در روشن کردن اکشنز (HTTP {gh_res.status}):\n`{err_txt[:180]}`",
            )
    except Exception as e:
        await send_bale_message(env, chat_id, f"❌ خطای شبکه گیت‌هاب: {e}")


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
        print(f"Bale send error: {e}")


async def send_bale_menu(env, chat_id: str, text: str):
    token = get_var(env, "BALE_BOT_TOKEN")
    keyboard = {
        "keyboard": [
            [{"text": "📸 راهنمای اسکرین‌شات"}, {"text": "📥 راهنمای دانلودر"}],
            [{"text": "⚡ لیست کامل دستورات"}, {"text": "📊 وضعیت ورکر"}],
            [{"text": "🧪 سنجش پینگ (5-تست)"}, {"text": "🧹 پاک‌سازی تاریخچه (اکشنز-پاک)"}],
            [{"text": "🔄 شوک و تنظیم مجدد وب‌هوک"}],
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


def render_public_shield() -> str:
    return """<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>Bale Bot 3.0 Edge</title>
    <style>
        body { background:#070b14; color:#94a3b8; font-family:system-ui,sans-serif; display:flex; align-items:center; justify-content:center; min-height:100vh; margin:0; }
        .box { background:#0f172a; border:1px solid #1e293b; padding:1.8rem; border-radius:18px; text-align:center; }
        h2 { color:#38bdf8; margin:0 0 0.5rem; font-size:1.15rem; }
    </style>
</head>
<body>
    <div class="box">
        <h2>🐍 Bale Bot 3.0 Relay</h2>
        <p>سرویس ورکر فعال است. برای دسترسی از لینک اختصاصی استفاده نمایید.</p>
    </div>
</body>
</html>"""


def render_dashboard(env, base_url: str, panel_uuid: str) -> str:
    repo = get_var(env, "GITHUB_REPO", "تنظیم‌نشده")
    admin = get_var(env, "ADMIN_CHAT_ID", "تنظیم‌نشده")
    panel_full_url = f"{base_url}/{panel_uuid}"

    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl" data-theme="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>پنل مدیریت ورکر بله بات ۳.۰</title>
    <style>
        :root {{
            --bg: #050811; --card: #0d1424; --inner: #131d33; --text: #f8fafc;
            --muted: #94a3b8; --accent: #38bdf8; --border: #1e293b;
        }}
        * {{ box-sizing: border-box; margin:0; padding:0; font-family:system-ui,sans-serif; }}
        body {{ background:var(--bg); color:var(--text); min-height:100vh; display:flex; align-items:center; justify-content:center; padding:1.2rem; }}
        .dash {{ width:100%; max-width:800px; background:var(--card); border:1px solid var(--border); border-radius:24px; padding:2rem; box-shadow:0 25px 60px rgba(0,0,0,0.6); }}
        .top {{ display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid var(--border); padding-bottom:1.2rem; margin-bottom:1.5rem; }}
        .badge {{ background:rgba(56,189,248,0.15); color:var(--accent); padding:4px 10px; border-radius:20px; font-size:0.75rem; font-weight:700; }}
        .pill {{ color:#4ade80; background:rgba(74,222,128,0.1); border:1px solid rgba(74,222,128,0.3); padding:5px 12px; border-radius:20px; font-size:0.8rem; font-weight:600; }}
        .url-box {{ background:rgba(56,189,248,0.08); border:1px dashed var(--accent); border-radius:14px; padding:1rem; margin-bottom:1.4rem; display:flex; justify-content:space-between; align-items:center; gap:10px; flex-wrap:wrap; }}
        .url-text {{ font-family:monospace; font-size:0.85rem; color:var(--accent); direction:ltr; }}
        .btn-copy {{ background:var(--card); border:1px solid var(--border); color:var(--text); padding:6px 14px; border-radius:8px; cursor:pointer; font-size:0.8rem; font-weight:600; }}
        .grid {{ display:grid; grid-template-columns:repeat(2, 1fr); gap:1rem; margin-bottom:1.5rem; }}
        @media(max-width:600px){{ .grid, .btns {{ grid-template-columns:1fr !important; }} }}
        .card {{ background:var(--inner); border:1px solid var(--border); padding:1rem; border-radius:14px; }}
        .card-lbl {{ font-size:0.75rem; color:var(--muted); margin-bottom:4px; }}
        .card-val {{ font-size:0.9rem; font-weight:700; color:var(--accent); direction:ltr; text-align:right; word-break:break-all; }}
        .btns {{ display:grid; grid-template-columns:repeat(2, 1fr); gap:0.8rem; margin-bottom:1.5rem; }}
        .btn {{ padding:12px; border-radius:12px; border:none; font-weight:700; cursor:pointer; font-size:0.88rem; transition:0.2s; }}
        .btn:hover {{ opacity:0.9; transform:translateY(-1px); }}
        .btn-blue {{ background:linear-gradient(135deg,#0284c7,#2563eb); color:#fff; }}
        .btn-outline {{ background:var(--inner); border:1px solid var(--border); color:var(--text); }}
        .console {{ background:#020408; border:1px solid var(--border); border-radius:14px; padding:1.2rem; font-family:monospace; font-size:0.82rem; color:#67e8f9; direction:ltr; text-align:left; max-height:200px; overflow-y:auto; white-space:pre-wrap; }}
    </style>
</head>
<body>
    <div class="dash">
        <div class="top">
            <div>
                <strong style="color:var(--accent); font-size:1.15rem;">🐍 پنل کنترل ورکر بله بات</strong>
                <span class="badge">v3.0</span>
            </div>
            <div>
                <span class="pill">● آنلاین و پایدار</span>
            </div>
        </div>

        <div class="url-box">
            <div>
                <div style="font-size:0.75rem; color:var(--muted); margin-bottom:2px;">🔐 نشانی اختصاصی پنل (UUID):</div>
                <div class="url-text" id="panelUrl">{panel_full_url}</div>
            </div>
            <button class="btn-copy" onclick="copyUrl()">📋 کپی لینک</button>
        </div>

        <div class="grid">
            <div class="card">
                <div class="card-lbl">🌐 دامنه ورکر کلودفلر</div>
                <div class="card-val">{base_url}</div>
            </div>
            <div class="card">
                <div class="card-lbl">📦 مخزن متصل گیت‌هاب</div>
                <div class="card-val">{repo}</div>
            </div>
            <div class="card">
                <div class="card-lbl">👤 شناسه ادمین مجاز</div>
                <div class="card-val">{admin}</div>
            </div>
            <div class="card">
                <div class="card-lbl">⚡ هسته رله</div>
                <div class="card-val" style="direction:rtl;">Cloudflare Native Python</div>
            </div>
        </div>

        <div class="btns">
            <button class="btn btn-blue" onclick="setWebhook()">🔄 ثبت وب‌هوک + ارسال پیام تایید به بله</button>
            <button class="btn btn-outline" onclick="checkWebhook()">📊 استعلام وضعیت وب‌هوک</button>
        </div>

        <div style="font-size:0.78rem; color:var(--muted); margin-bottom:6px;">📋 لاگ زنده بله:</div>
        <pre class="console" id="logBox">> برای بررسی وضعیت، کلیک کنید...</pre>
    </div>

    <script>
        const API = "/{panel_uuid}/api";
        function copyUrl() {{
            navigator.clipboard.writeText(document.getElementById('panelUrl').textContent);
            alert('آدرس پنل کپی شد!');
        }}
        async function setWebhook() {{
            const box = document.getElementById('logBox');
            box.textContent = '> در حال ثبت وب‌هوک در بله...';
            try {{
                const r = await fetch(API + '/set-webhook');
                const d = await r.json();
                box.textContent = JSON.stringify(d, null, 2);
            }} catch(e) {{
                box.textContent = 'خطا: ' + e;
            }}
        }}
        async function checkWebhook() {{
            const box = document.getElementById('logBox');
            box.textContent = '> در حال دریافت وضعیت وب‌هوک...';
            try {{
                const r = await fetch(API + '/webhook-info');
                const d = await r.json();
                box.textContent = JSON.stringify(d, null, 2);
            }} catch(e) {{
                box.textContent = 'خطا: ' + e;
            }}
        }}
    </script>
</body>
</html>"""
