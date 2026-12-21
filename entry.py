"""
Bale Bot 3.0 - Cloudflare Native Python Relay
رله هوشمند و ایمن پیام‌رسان بله و گیت‌هاب اکشنز (نسخه ۳.۰)
"""

from workers import WorkerEntrypoint, Response, fetch
import json
import re
from urllib.parse import urlparse


def get_var(env, key: str, default: str = "") -> str:
    """خواندن امن متغیرها از بخش [vars] فایل wrangler.toml"""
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

        # ۱. صفحه ریشه (/): محافظ امنیتی و استتار
        if path == "/":
            return Response(
                render_public_shield(),
                headers={"Content-Type": "text/html; charset=utf-8"},
            )

        # ۲. داشبورد مدیریت وب محافظت‌شده با UUID
        if path == panel_prefix:
            return Response(
                render_dashboard(self.env, base_url, panel_uuid),
                headers={"Content-Type": "text/html; charset=utf-8"},
            )

        # ۳. وب‌سرویس تنظیم خودکار وب‌هوک + ارسال پیام خوش‌آمد و لینک به بله
        if path == f"{panel_prefix}/api/set-webhook":
            if not bale_token:
                return Response.json({"ok": False, "description": "متغیر BALE_BOT_TOKEN تنظیم نشده است."}, status=400)

            webhook_target = f"{base_url}/webhook"
            res = await fetch(
                f"https://tapi.bale.ai/bot{bale_token}/setWebhook",
                method="POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps({"url": webhook_target}),
            )
            set_data = await res.json()

            # ارسال خودکار اعلان و لینک پنل به پیوی ادمین
            if set_data.get("ok") and admin_chat_id:
                notify = (
                    "🎉 **وب‌هوک بله بات ۳.۰ با موفقیت روی ورکر ست شد!**\n"
                    "━━━━━━━━━━━━━━━━━━━━\n"
                    f"🌐 نشانی ورکر: `{base_url}`\n\n"
                    f"🔐 **لینک اختصاصی ورود به داشبورد وب:**\n"
                    f"{base_url}/{panel_uuid}\n\n"
                    "✨ ربات آماده دریافت تمام دستورات تصویربرداری، دانلود و پایش است.\n"
                    "برای مشاهده گزینه‌ها کافیست در چت دستور `/start` را ارسال کنید."
                )
                await fetch(
                    f"https://tapi.bale.ai/bot{bale_token}/sendMessage",
                    method="POST",
                    headers={"Content-Type": "application/json"},
                    body=json.dumps({"chat_id": admin_chat_id, "text": notify}),
                )

            return Response.json(set_data)

        # ۴. وب‌سرویس استعلام وضعیت وب‌هوک
        if path == f"{panel_prefix}/api/webhook-info":
            if not bale_token:
                return Response.json({"ok": False, "description": "BALE_BOT_TOKEN یافت نشد."}, status=400)
            res = await fetch(f"https://tapi.bale.ai/bot{bale_token}/getWebhookInfo")
            data = await res.json()
            return Response.json(data)

        # ۵. وب‌سرویس قطع وب‌هوک
        if path == f"{panel_prefix}/api/delete-webhook":
            if not bale_token:
                return Response.json({"ok": False, "description": "BALE_BOT_TOKEN یافت نشد."}, status=400)
            res = await fetch(f"https://tapi.bale.ai/bot{bale_token}/deleteWebhook", method="POST")
            data = await res.json()
            return Response.json(data)

        # ۶. دریافت وب‌هوک پیام‌ها از سرورهای بله (POST /webhook)
        if path == "/webhook" and request.method == "POST":
            try:
                update = await request.json()
                if isinstance(update, dict):
                    await handle_bale_update(self.env, update, base_url, panel_uuid)
            except Exception as ex:
                print(f"Error handling webhook: {ex}")
            return Response("OK", status=200)

        return Response("Not Found", status=404)


# ==============================================================================
# پردازش پیام‌های چت و فیلترهای احراز هویت
# ==============================================================================
async def handle_bale_update(env, update: dict, base_url: str, panel_uuid: str):
    message = update.get("message")
    if not isinstance(message, dict):
        return

    chat = message.get("chat") or {}
    sender = message.get("from") or {}

    # فیلتر ۱: مسدودسازی گروه‌ها و کانال‌ها (فقط چت خصوصی مجاز است)
    if chat.get("type") != "private":
        return

    admin_chat_id = get_var(env, "ADMIN_CHAT_ID")
    chat_id = str(chat.get("id", "")).strip()
    sender_id = str(sender.get("id", "")).strip()

    # فیلتر ۲: احراز هویت قطعی؛ نادیده گرفتن کامل پیام‌های غیر ادمین بدون کوچک‌ترین واکنش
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

    # منوی استارت و خوش‌آمدگویی
    if text in ("/start", "منو", "شروع", "سلام"):
        welcome = (
            "سلام رفیق! 👋 به ربات همه‌منظوره **بله بات ۳.۰** خوش آمدی 👑\n\n"
            "🟢 **وضعیت هسته:** آنلاین و پایدار (Cloudflare Python)\n"
            f"📦 **مخزن متصل:** `{repo}`\n"
            f"🔐 **داشبورد مدیریت ورکر:**\n{panel_url}\n\n"
            "از کلیدهای منظم زیر برای دسترسی سریع به راهنماها استفاده کن یا دستور خودت را مستقیماً بنویس:"
        )
        await send_bale_menu(env, chat_id, welcome)
        return

    # راهنمای اسکرین‌شات
    if text == "📸 راهنمای اسکرین‌شات":
        help_msg = (
            "📸 **راهنمای جامع تصویربرداری از وب (موتور ۳.۰):**\n"
            "────────────────────\n"
            "• **اسکرین‌شات استاندارد تمام‌صفحه:**\n"
            "`بک-آپ-(https://example.com)`\n\n"
            "• **خزش هوشمند و تصویر تمام صفحات/مقالات:**\n"
            "`بک-آپ-(https://example.com(کل))`\n\n"
            "• **تغییر پسوند خروجی برای دور زدن محدودیت‌ها:**\n"
            "`بک-آپ-(https://example.com)-(txt)`\n\n"
            "• **ارسال مستقیم تصاویر به کانال:**\n"
            "`بک-آپ-(https://example.com)-(کانال)`\n\n"
            "• **ترکیب پسوند و کانال همزمان:**\n"
            "`بک-آپ-(https://example.com)-(txt)-(کانال)`"
        )
        await send_bale_message(env, chat_id, help_msg)
        return

    # راهنمای دانلودر
    if text == "📥 راهنمای دانلودر":
        help_msg = (
            "📥 **راهنمای جامع دانلود فایل و استریم (موتور ۳.۰):**\n"
            "────────────────────\n"
            "• **دانلود فایل معمولی (تا ۵۰ گیگابایت با پارت‌های ۴۰ مگابایت):**\n"
            "`بک-آپ-دانلود-(https://site.com/file.zip)`\n\n"
            "• **دانلود مستقیم لایو و استریم‌های ویدیویی (m3u8 / HLS):**\n"
            "`بک-آپ-دانلود-(https://site.com/video.m3u8)`\n\n"
            "• **دانلود چند فایل همزمان (حداکثر ۱۰ لینک):**\n"
            "`بک-آپ-دانلود-(https://a.com/1.zip https://b.com/2.mp4)`\n\n"
            "• **دانلود و ارسال مستقیم پارت‌ها به کانال بله:**\n"
            "`بک-آپ-دانلود-(https://site.com/file.apk)-(کانال)`\n\n"
            "• **تغییر پسوند پارت‌های فشرده (عبور از فیلتر بله):**\n"
            "`بک-آپ-دانلود-(https://site.com/file.rar)-(txt)`"
        )
        await send_bale_message(env, chat_id, help_msg)
        return

    # راهنمای کامل تمامی دستورات پروژه
    if text in ("⚡ لیست کامل دستورات", "راهنما", "دستورات"):
        full_help = (
            "📋 **فهرست جامع تمامی دستورات موتور ۳.۰ (قابل کپی):**\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "🔹 **دستورات تصویربرداری:**\n"
            "• `بک-آپ-(https://example.com)`\n"
            "• `بک-آپ-(https://example.com(کل))`\n"
            "• `بک-آپ-(https://example.com)-(txt)`\n"
            "• `بک-آپ-(https://example.com)-(کانال)`\n\n"
            "🔹 **دستورات دانلود فایل و استریم:**\n"
            "• `بک-آپ-دانلود-(https://example.com/file.zip)`\n"
            "• `بک-آپ-دانلود-(https://example.com/video.m3u8)`\n"
            "• `بک-آپ-دانلود-(https://example.com/file.apk)-(کانال)`\n"
            "• `بک-آپ-دانلود-(https://example.com/file.zip)-(txt)`\n\n"
            "🔹 **ابزارهای سیستمی و مدیریتی:**\n"
            "• `5-تست` : تست پینگ و پایداری شبکه با ۵ پکت زنده\n"
            "• `اکشنز-پاک` : پاک‌سازی کامل تاریخچه اجراهای گیت‌هاب اکشنز\n"
            "• `شناسه-چت-بله` : شنود ۵ دقیقه‌ای و ثبت خودکار آیدی پیوی\n"
            "• `شناسه-کانال-بله` : شنود ۵ دقیقه‌ای و ثبت آیدی کانال مقصد\n"
            "• `تست-بله` : شنود و تست اکوی پیام‌ها به مدت ۵ دقیقه"
        )
        await send_bale_message(env, chat_id, full_help)
        return

    # وضعیت ورکر
    if text in ("📊 وضعیت ورکر", "🔄 وضعیت ورکر"):
        status_msg = (
            "🟢 **ورکر پایتونی کلودفلر کاملاً آنلاین و آماده است!**\n\n"
            f"🌐 دامنه ورکر: `{base_url}`\n"
            f"📦 مخزن اجرایی: `{repo}`\n"
            f"🔐 پنل مدیریت اختصاصی شما:\n{panel_url}"
        )
        await send_bale_message(env, chat_id, status_msg)
        return

    # ترجمه هوشمند دکمه‌های منو به دستور اصلی موتور bale_bot.yml
    dispatch_cmd = text
    if text == "🧪 سنجش پینگ (5-تست)":
        dispatch_cmd = "5-تست"
    elif text == "🧹 پاک‌سازی تاریخچه (اکشنز-پاک)":
        dispatch_cmd = "اکشنز-پاک"

    # بررسی تطابق با فرمت‌های مجاز bale_bot.yml
    is_valid_command = bool(
        re.search(
            r"^(بک[\s\-\u200c]*آپ|تست[\s\-\u200c]*5|5[\s\-\u200c]*تست|تست[\s\-\u200c]*بله|اکشنز[\s\-\u200c]*پاک|شناسه[\s\-\u200c]*چت|شناسه[\s\-\u200c]*کانال)",
            dispatch_cmd,
        )
    )
    if not is_valid_command:
        return

    if not repo or not gh_pat:
        await send_bale_message(
            env,
            chat_id,
            "⚠️ تنظیمات `GITHUB_REPO` یا `GITHUB_PAT` در فایل wrangler.toml تکمیل نشده است.",
        )
        return

    # پیام اولیه ثبت دستور
    await send_bale_message(
        env,
        chat_id,
        "🚀 **دستور دریافت شد رفیق!**\nدر حال ارسال به GitHub Actions و استارت موتور اصلی...",
    )

    # ارسال درخواست Dispatch به API گیت‌هاب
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
            "✅ **موتور اکشنز با موفقیت روشن شد!**\nپردازش آغاز شد و نتایج به زودی در چت (یا کانال) ارسال می‌شود.",
        )
    else:
        err_txt = await gh_res.text()
        await send_bale_message(
            env,
            chat_id,
            f"❌ **خطا در اتصال به گیت‌هاب (کد HTTP {gh_res.status}):**\n`{err_txt[:200]}`",
        )


async def send_bale_message(env, chat_id: str, text: str):
    token = get_var(env, "BALE_BOT_TOKEN")
    await fetch(
        f"https://tapi.bale.ai/bot{token}/sendMessage",
        method="POST",
        headers={"Content-Type": "application/json"},
        body=json.dumps({"chat_id": chat_id, "text": text}),
    )


async def send_bale_menu(env, chat_id: str, text: str):
    token = get_var(env, "BALE_BOT_TOKEN")
    # چیدمان زیبا و چشم‌نواز دکمه‌های کیبورد
    keyboard = {
        "keyboard": [
            [{"text": "📸 راهنمای اسکرین‌شات"}, {"text": "📥 راهنمای دانلودر"}],
            [{"text": "⚡ لیست کامل دستورات"}, {"text": "📊 وضعیت ورکر"}],
            [{"text": "🧪 سنجش پینگ (5-تست)"}, {"text": "🧹 پاک‌سازی تاریخچه (اکشنز-پاک)"}],
        ],
        "resize_keyboard": True,
    }
    await fetch(
        f"https://tapi.bale.ai/bot{token}/sendMessage",
        method="POST",
        headers={"Content-Type": "application/json"},
        body=json.dumps({"chat_id": chat_id, "text": text, "reply_markup": keyboard}),
    )


# ==============================================================================
# صفحات وب: استتار ریشه و پنل وب اختصاصی
# ==============================================================================
def render_public_shield() -> str:
    return """<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <title>Bale Bot 3.0 Relay</title>
    <style>
        body { background:#070b14; color:#94a3b8; font-family:system-ui,Tahoma,sans-serif; display:flex; align-items:center; justify-content:center; min-height:100vh; margin:0; }
        .box { background:#0f172a; border:1px solid #1e293b; padding:1.8rem 2.4rem; border-radius:18px; text-align:center; }
        h2 { color:#38bdf8; margin:0 0 0.5rem; font-size:1.15rem; }
        p { margin:0; font-size:0.85rem; }
    </style>
</head>
<body>
    <div class="box">
        <h2>🐍 Bale Bot 3.0 Native Python Edge</h2>
        <p>ورکر فعال است. برای ورود به داشبورد از مسیر اختصاصی UUID خود استفاده کنید.</p>
    </div>
</body>
</html>"""


def render_dashboard(env, base_url: str, panel_uuid: str) -> str:
    repo = get_var(env, "GITHUB_REPO", "ثبت‌نشده")
    admin = get_var(env, "ADMIN_CHAT_ID", "ثبت‌نشده")
    panel_full_url = f"{base_url}/{panel_uuid}"

    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl" data-theme="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>پنل مدیریت بله بات ۳.۰</title>
    <style>
        :root {{
            --bg: #050811; --card: #0d1424; --inner: #131d33; --text: #f8fafc;
            --muted: #94a3b8; --accent: #38bdf8; --border: #1e293b;
        }}
        * {{ box-sizing: border-box; margin:0; padding:0; font-family:system-ui,Tahoma,sans-serif; }}
        body {{ background:var(--bg); color:var(--text); min-height:100vh; display:flex; align-items:center; justify-content:center; padding:1.2rem; }}
        .dash {{ width:100%; max-width:820px; background:var(--card); border:1px solid var(--border); border-radius:24px; padding:2rem; box-shadow:0 25px 60px rgba(0,0,0,0.6); }}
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
        .console {{ background:#020408; border:1px solid var(--border); border-radius:14px; padding:1.2rem; font-family:monospace; font-size:0.82rem; color:#67e8f9; direction:ltr; text-align:left; max-height:220px; overflow-y:auto; white-space:pre-wrap; }}
    </style>
</head>
<body>
    <div class="dash">
        <div class="top">
            <div>
                <strong style="color:var(--accent); font-size:1.15rem;">🐍 رله پایتونی بله بات</strong>
                <span class="badge">v3.0</span>
            </div>
            <div>
                <span class="pill">● فعال و آماده</span>
            </div>
        </div>

        <div class="url-box">
            <div>
                <div style="font-size:0.75rem; color:var(--muted); margin-bottom:2px;">🔐 نشانی اختصاصی و امن پنل شما (UUID):</div>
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

        <div style="font-size:0.78rem; color:var(--muted); margin-bottom:6px;">📋 خروجی وب‌سرویس بله:</div>
        <pre class="console" id="logBox">> برای فعال‌سازی اتصال و دریافت پیام در بله، دکمه بالا را بزنید...</pre>
    </div>

    <script>
        const API = "/{panel_uuid}/api";
        function copyUrl() {{
            navigator.clipboard.writeText(document.getElementById('panelUrl').textContent);
            alert('آدرس پنل کپی شد!');
        }}
        async function setWebhook() {{
            const box = document.getElementById('logBox');
            box.textContent = '> در حال ثبت وب‌هوک در بله و ارسال تاییدیه به چت...';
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
            box.textContent = '> در حال دریافت وضعیت وب‌هوک از بله...';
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
