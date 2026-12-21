export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const path = url.pathname;
    const baseUrl = url.origin;

    // ۱. پنل وب داشبورد مدیریتی تاریک
    if (path === "/" || path === "/dashboard") {
      return new Response(renderDashboard(env, baseUrl), {
        headers: { "Content-Type": "text/html; charset=utf-8" },
      });
    }

    // ۲. وب‌سرویس تنظیم خودکار وب‌هوک
    if (path === "/api/set-webhook") {
      const webhookUrl = `${baseUrl}/webhook`;
      const baleRes = await fetch(`https://tapi.bale.ai/bot${env.BALE_BOT_TOKEN}/setWebhook`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: webhookUrl })
      });
      const data = await baleRes.json();
      return new Response(JSON.stringify(data, null, 2), {
        headers: { "Content-Type": "application/json; charset=utf-8" }
      });
    }

    // ۳. استعلام وضعیت وب‌هوک
    if (path === "/api/webhook-info") {
      const baleRes = await fetch(`https://tapi.bale.ai/bot${env.BALE_BOT_TOKEN}/getWebhookInfo`);
      const data = await baleRes.json();
      return new Response(JSON.stringify(data, null, 2), {
        headers: { "Content-Type": "application/json; charset=utf-8" }
      });
    }

    // ۴. دریافت وب‌هوک از بله
    if (path === "/webhook" && request.method === "POST") {
      try {
        const update = await request.json();
        ctx.waitUntil(handleBaleUpdate(update, env));
      } catch (e) {
        console.error(e);
      }
      return new Response("OK", { status: 200 });
    }

    return new Response("Not Found", { status: 404 });
  }
};

async function handleBaleUpdate(update, env) {
  const message = update.message;
  if (!message || !message.text) return;

  const chatId = String(message.chat.id);
  const text = message.text.trim();

  // بررسی دسترسی ادمین
  if (chatId !== String(env.ADMIN_CHAT_ID)) {
    await sendBaleMessage(env, chatId, "⛔ دسترسی غیرمجاز. شما ادمین این ربات نیستید.");
    return;
  }

  if (text === "/start" || text === "منو" || text === "شروع") {
    const welcome = `سلام رفیق! 👋 به پنل هوشمند بله بات ۳.۰ خوش آمدی 👑\n\n` +
                    `🌐 وضعیت پل ارتباطی: آنلاین و متصل به ورکر\n` +
                    `📦 مخزن: \`${env.GITHUB_REPO}\`\n\n` +
                    `از دکمه‌های زیر استفاده کن یا دستورت را مستقیماً بفرست:`;
    await sendBaleMenu(env, chatId, welcome);
    return;
  }

  if (text === "📸 راهنمای اسکرین‌شات") {
    const help = `📸 **فرمت دستورهای تصویربرداری:**\n\n` +
                 `• \`بک-آپ-(https://example.com)\`\n` +
                 `• \`بک-آپ-(https://example.com(کل))\`\n` +
                 `• \`بک-آپ-(https://example.com)-(txt)-(کانال)\``;
    await sendBaleMessage(env, chatId, help);
    return;
  }

  if (text === "📥 راهنمای دانلودر") {
    const help = `📥 **فرمت دستورهای دانلود فایل و استریم:**\n\n` +
                 `• \`بک-آپ-دانلود-(https://site.com/file.apk)\`\n` +
                 `• \`بک-آپ-دانلود-(https://site.com/video.m3u8)-(txt)\`\n` +
                 `• \`بک-آپ-دانلود-(https://site.com/file.zip)-(کانال)\``;
    await sendBaleMessage(env, chatId, help);
    return;
  }

  if (text === "🔄 وضعیت ورکر") {
    await sendBaleMessage(env, chatId, `🟢 **ورکر کاملاً آنلاین و فعال است!**\nآماده ارسال دستورات به Actions.`);
    return;
  }

  // تشخیص فرامین اجرایی و ارسال به Actions
  const isCommand = /^(بک[\s\-\u200c]*آپ|تست5|تست[\s\-\u200c]*بله|اکشنز[\s\-\u200c]*پاک)/.test(text);

  if (isCommand) {
    await sendBaleMessage(env, chatId, `🚀 **دستور دریافت شد رفیق!**\nدر حال فعال‌سازی موتور پردازش GitHub Actions...`);

    const ghRes = await fetch(`https://api.github.com/repos/${env.GITHUB_REPO}/actions/workflows/bale_bot.yml/dispatches`, {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${env.GITHUB_PAT}`,
        "Accept": "application/vnd.github+json",
        "User-Agent": "Bale-Bot-3.0-Relay",
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        ref: "main",
        inputs: { manual_command: text }
      })
    });

    if (ghRes.status === 204) {
      await sendBaleMessage(env, chatId, `✅ **اکشنز با موفقیت روشن شد!**\nپردازش آغاز شد؛ گزارش‌ها و فایل‌ها مستقیماً ارسال خواهند شد.`);
    } else {
      const errBody = await ghRes.text();
      await sendBaleMessage(env, chatId, `❌ **خطا در اتصال به گیت‌هاب (HTTP ${ghRes.status}):**\n\`${errBody.slice(0, 200)}\`\n💡 لطفاً توکن دسترسی PAT را بررسی کنید.`);
    }
  }
}

async function sendBaleMessage(env, chatId, text) {
  await fetch(`https://tapi.bale.ai/bot${env.BALE_BOT_TOKEN}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: chatId, text: text })
  });
}

async function sendBaleMenu(env, chatId, text) {
  const keyboard = {
    keyboard: [
      [{ text: "📸 راهنمای اسکرین‌شات" }, { text: "📥 راهنمای دانلودر" }],
      [{ text: "تست5" }, { text: "اکشنز-پاک" }],
      [{ text: "🔄 وضعیت ورکر" }]
    ],
    resize_keyboard: true
  };
  await fetch(`https://tapi.bale.ai/bot${env.BALE_BOT_TOKEN}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: chatId, text: text, reply_markup: keyboard })
  });
}

function renderDashboard(env, baseUrl) {
  return `<!DOCTYPE html>
<html lang="fa" dir="rtl" data-theme="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>داشبورد مدیریتی بله بات v${env.VERSION || '3.0'}</title>
    <style>
        :root {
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
        }
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Tahoma, sans-serif; }
        body { background: var(--bg); color: var(--text-main); min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 1.5rem; }
        .dashboard { width: 100%; max-width: 860px; background: var(--card-bg); border: 1px solid var(--border); border-radius: 20px; padding: 2rem; box-shadow: 0 10px 40px rgba(0,0,0,0.5); }
        .top-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.8rem; border-bottom: 1px solid var(--border); padding-bottom: 1rem; }
        .brand { font-size: 1.3rem; font-weight: 800; color: var(--accent); }
        .status-pill { font-size: 0.85rem; color: #4ade80; background: rgba(74,222,128,0.1); padding: 4px 10px; border-radius: 20px; border: 1px solid rgba(74,222,128,0.2); }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 1rem; margin-bottom: 1.8rem; }
        .card { background: var(--card-inner); border: 1px solid var(--border); border-radius: 14px; padding: 1rem; }
        .label { font-size: 0.8rem; color: var(--text-muted); margin-bottom: 4px; }
        .value { font-size: 0.95rem; font-weight: 700; color: var(--accent); word-break: break-all; }
        .buttons { display: flex; flex-wrap: wrap; gap: 0.8rem; margin-bottom: 1.5rem; }
        .btn { flex: 1; min-width: 190px; padding: 12px 16px; border-radius: 12px; border: none; font-weight: 700; cursor: pointer; text-align: center; font-size: 0.88rem; transition: all 0.2s; }
        .btn-blue { background: var(--btn-primary); color: #fff; }
        .btn-blue:hover { background: var(--btn-hover); }
        .btn-outline { background: transparent; border: 1px solid var(--border); color: var(--text-main); }
        .btn-outline:hover { background: var(--card-inner); border-color: var(--accent); }
        .console { background: var(--console-bg); border: 1px solid var(--border); border-radius: 14px; padding: 1.2rem; font-family: monospace; font-size: 0.85rem; color: #a5f3fc; direction: ltr; text-align: left; max-height: 250px; overflow-y: auto; white-space: pre-wrap; }
        .footer { margin-top: 1.5rem; text-align: center; font-size: 0.78rem; color: var(--text-muted); }
    </style>
</head>
<body>
    <div class="dashboard">
        <div class="top-bar">
            <div class="brand">👑 Bale Bot 3.0 Relay Engine <span style="font-size:0.75rem; background:rgba(56,189,248,0.15); padding:3px 8px; border-radius:8px;">v${env.VERSION || '3.0'}</span></div>
            <span class="status-pill">● متصل و آنلاین</span>
        </div>

        <div class="grid">
            <div class="card">
                <div class="label">🌐 آدرس ورکر کلودفلر (شناسایی خودکار)</div>
                <div class="value">${baseUrl}</div>
            </div>
            <div class="card">
                <div class="label">👤 شناسه ادمین بله</div>
                <div class="value">${env.ADMIN_CHAT_ID}</div>
            </div>
            <div class="card">
                <div class="label">📦 مخزن متصل گیت‌هاب</div>
                <div class="value">${env.GITHUB_REPO}</div>
            </div>
            <div class="card">
                <div class="label">⚡️ وضعیت پل ارتباطی</div>
                <div class="value">دوکاره (بله چت + Actions)</div>
            </div>
        </div>

        <div class="buttons">
            <button class="btn btn-blue" onclick="setWebhook()">🔄 تنظیم مجدد وب‌هوک بله</button>
            <button class="btn btn-outline" onclick="fetchLogs()">📊 استعلام زنده وضعیت ربات (JSON)</button>
        </div>

        <div class="label" style="margin-bottom: 6px;">📋 خروجی زنده وب‌سرویس بله:</div>
        <pre class="console" id="logBox">> سیستم با موفقیت لود شد. وب‌هوک به طور خودکار فعال است.</pre>

        <div class="footer">Cloudflare Native Edge Runtime | Bale Bot 3.0 Hybrid Engine</div>
    </div>

    <script>
        window.addEventListener('DOMContentLoaded', () => {
            setWebhook();
        });

        async function setWebhook() {
            const box = document.getElementById('logBox');
            box.textContent = '> در حال تنظیم خودکار وب‌هوک با آدرس ورکر...';
            try {
                const res = await fetch('/api/set-webhook');
                const data = await res.json();
                box.textContent = JSON.stringify(data, null, 2);
            } catch(e) {
                box.textContent = JSON.stringify({"error": String(e)}, null, 2);
            }
        }

        async function fetchLogs() {
            const box = document.getElementById('logBox');
            box.textContent = '> در حال دریافت اطلاعات وب‌هوک از سرورهای بله...';
            try {
                const res = await fetch('/api/webhook-info');
                const data = await res.json();
                box.textContent = JSON.stringify(data, null, 2);
            } catch(e) {
                box.textContent = JSON.stringify({"error": String(e)}, null, 2);
            }
        }
    </script>
</body>
</html>`;
}
