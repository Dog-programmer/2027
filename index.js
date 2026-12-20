const VERSION = "3.1";

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/$/, "");
    const baseUrl = `${url.protocol}//${url.host}`;

    const token = (env.BALE_BOT_TOKEN || "").trim();
    const allowedChatId = (env.ALLOWED_CHAT_ID || "744546195").trim();
    const repo = (env.GITHUB_REPO || "").trim();
    const pat = (env.GITHUB_PAT || "").trim();
    const workflow = (env.WORKFLOW_FILE || "bale_bot.yml").trim();

    // ۱. وب‌هوک دریافتی از پیام‌رسان بله
    if (path === "/webhook" && request.method === "POST") {
      return await handleBaleWebhook(request, token, allowedChatId, repo, pat, workflow);
    }

    // ۲. ثبت وب‌هوک در بله
    if (path === "/api/set-webhook") {
      const webhookUrl = `${baseUrl}/webhook`;
      const res = await baleApiCall(token, "setWebhook", { url: webhookUrl });
      return new Response(JSON.stringify(res, null, 2), {
        headers: { "Content-Type": "application/json; charset=utf-8" },
      });
    }

    // ۳. استعلام وب‌هوک و اطلاعات ربات
    if (path === "/api/webhook-info") {
      const meInfo = await baleApiCall(token, "getMe");
      const whInfo = await baleApiCall(token, "getWebhookInfo");
      return new Response(
        JSON.stringify({
          bot_info: meInfo,
          webhook_info: whInfo,
          relay_status: "Active & Connected to GitHub Actions",
        }, null, 2),
        { headers: { "Content-Type": "application/json; charset=utf-8" } }
      );
    }

    // ۴. تست اختصاصی اعتبار توکن گیت‌هاب
    if (path === "/api/test-github") {
      return await testGithubConnection(repo, pat);
    }

    // ۵. حذف وب‌هوک
    if (path === "/api/delete-webhook") {
      const res = await baleApiCall(token, "deleteWebhook");
      return new Response(JSON.stringify(res, null, 2), {
        headers: { "Content-Type": "application/json; charset=utf-8" },
      });
    }

    // ۶. صفحه اصلی داشبورد
    return new Response(renderDashboard(baseUrl, allowedChatId, repo, pat), {
      headers: { "Content-Type": "text/html; charset=utf-8" },
    });
  },
};

async function testGithubConnection(repo, pat) {
  if (!pat || pat === "PUT_YOUR_GHP_TOKEN_HERE") {
    return new Response(JSON.stringify({
      ok: false,
      error: "توکن گیت‌هاب هنوز وارد نشده است! توکن با ghp_ را در تنظیمات کلودفلر وارد کنید."
    }, null, 2), { headers: { "Content-Type": "application/json; charset=utf-8" } });
  }

  const testUrl = `https://api.github.com/repos/${repo}`;
  try {
    const res = await fetch(testUrl, {
      headers: {
        Authorization: `Bearer ${pat}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "Bale-Bot-3.1-Worker",
      },
    });
    const data = await res.json();
    if (res.status === 200) {
      return new Response(JSON.stringify({
        ok: true,
        status: "Connected ✅",
        repository: data.full_name,
        message: "توکن کاملاً معتبر است و دسترسی به گیت‌هاب برقرار است! آماده اجرای دستورات بله."
      }, null, 2), { headers: { "Content-Type": "application/json; charset=utf-8" } });
    } else {
      return new Response(JSON.stringify({
        ok: false,
        status: `HTTP ${res.status} ❌`,
        error: data.message || "Bad credentials",
        hint: "توکن اشتباه یا منقضی است. توکن جدید با دسترسی repo و workflow بسازید."
      }, null, 2), { headers: { "Content-Type": "application/json; charset=utf-8" } });
    }
  } catch (e) {
    return new Response(JSON.stringify({ ok: false, error: String(e) }, null, 2), {
      headers: { "Content-Type": "application/json; charset=utf-8" }
    });
  }
}

async function handleBaleWebhook(request, token, allowedId, repo, pat, workflow) {
  let data;
  try {
    data = await request.json();
  } catch (e) {
    return new Response("Bad Request", { status: 400 });
  }

  const msg = data.message || data.edited_message || {};
  const chat = msg.chat || {};
  const senderId = String(chat.id || "").trim();
  const text = String(msg.text || "").trim();

  if (!senderId || (allowedId && senderId !== allowedId)) {
    return new Response("Unauthorized", { status: 200 });
  }

  if (["/start", "شروع", "راهنما", "/help"].includes(text)) {
    const guide =
      `👑 **به پنل مدیریت بله بات نسخه ۳.۰ خوش آمدید رفیق!**\n` +
      `────────────────────\n` +
      `دستور خود را بفرستید تا فوراً گیت‌هاب اکشنز اجرا شود:\n\n` +
      `📸 **اسکرین‌شات تمام‌صفحه:**\n` +
      `• \`بک-آپ-(https://example.com)\`\n` +
      `• \`بک-آپ-(https://example.com)-(txt)\`\n` +
      `• \`بک-آپ-(https://example.com)-(کانال)\`\n` +
      `• \`بک-آپ-(https://example.com(کل))-(txt)-(کانال)\`\n\n` +
      `📥 **دانلودر فایل و ویدیو (تا ۵۰ گیگ):**\n` +
      `• \`بک-آپ-دانلود-(https://example.com/file.zip)\`\n` +
      `• \`بک-آپ-دانلود-(https://example.com/video.m3u8)-(mp4)\`\n` +
      `• \`بک-آپ-دانلود-(https://example.com/file.zip)-(txt)-(کانال)\`\n\n` +
      `⚙️ **دستورات سیستم:**\n` +
      `• \`تست5\` | \`تست-بله\` | \`اکشنز-پاک\`\n` +
      `────────────────────\n` +
      `🚀 ورکر پیام را تحویل گرفت و به اکشنز وصل شد!`;
    await sendBaleMessage(token, senderId, guide);
    return new Response("OK", { status: 200 });
  }

  const isBackup = text.startsWith("بک-آپ-(") || text.startsWith("بک-آپ (");
  const isDl = text.startsWith("بک-آپ-دانلود-(") || text.startsWith("بک-آپ-دانلود (");
  const isSys = ["تست5", "تست-بله", "اکشنز-پاک", "شناسه-چت-بله", "شناسه-کانال-بله"].includes(text);

  if (isBackup || isDl || isSys) {
    await sendBaleMessage(
      token,
      senderId,
      `⚡️ **دستور دریافت شد رفیق!**\n\n` +
      `📝 فرمان: \`${text.slice(0, 100)}\`\n` +
      `🚀 در حال ارسال به موتور اکشنز...`
    );

    const { ok, errMsg } = await triggerGithub(pat, repo, workflow, text);
    if (!ok) {
      await sendBaleMessage(
        token,
        senderId,
        `❌ **خطا در راه‌اندازی اکشنز:**\n\`${errMsg}\`\n\n💡 توکن GITHUB_PAT در کلودفلر نامعتبر است. از پنل وب گزینه تست گیت‌هاب را بزنید.`
      );
    }
    return new Response("OK", { status: 200 });
  }

  await sendBaleMessage(
    token,
    senderId,
    "⚠️ دستور ناشناخته است. برای مشاهده لیست دستورات، `/start` را بفرستید."
  );
  return new Response("OK", { status: 200 });
}

async function baleApiCall(token, method, payload = {}) {
  const url = `https://tapi.bale.ai/bot${token}/${method}`;
  try {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    return await res.json();
  } catch (e) {
    return { ok: false, error: String(e) };
  }
}

async function sendBaleMessage(token, chatId, text) {
  return await baleApiCall(token, "sendMessage", { chat_id: chatId, text });
}

async function triggerGithub(pat, repo, workflow, command) {
  const url = `https://api.github.com/repos/${repo}/actions/workflows/${workflow}/dispatches`;
  try {
    const res = await fetch(url, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${pat}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "Bale-Bot-3.1-Worker",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        ref: "main",
        inputs: { manual_command: command },
      }),
    });
    if (res.status === 204) return { ok: true, errMsg: "" };
    const txt = await res.text();
    return { ok: false, errMsg: `HTTP ${res.status}: ${txt}` };
  } catch (e) {
    return { ok: false, errMsg: String(e) };
  }
}

function renderDashboard(baseUrl, adminId, repo, pat) {
  const hasPat = pat && pat !== "PUT_YOUR_GHP_TOKEN_HERE";
  const patMasked = hasPat ? `${pat.slice(0, 6)}...${pat.slice(-4)}` : "تنظیم نشده ⚠️";

  return `<!DOCTYPE html>
<html lang="fa" dir="rtl" data-theme="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>داشبورد مدیریتی بله بات v${VERSION}</title>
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
            --btn-danger: #ef4444;
            --console-bg: #030712;
        }
        [data-theme="light"] {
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
        }
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, Tahoma, sans-serif; }
        body { background: var(--bg); color: var(--text-main); min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 1.5rem; }
        .dashboard { width: 100%; max-width: 860px; background: var(--card-bg); border: 1px solid var(--border); border-radius: 20px; padding: 2rem; box-shadow: 0 10px 40px rgba(0,0,0,0.5); }
        .top-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.8rem; border-bottom: 1px solid var(--border); padding-bottom: 1rem; }
        .brand { font-size: 1.3rem; font-weight: 800; color: var(--accent); }
        .theme-toggle { background: var(--card-inner); border: 1px solid var(--border); color: var(--text-main); padding: 8px 14px; border-radius: 12px; cursor: pointer; font-size: 0.85rem; }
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
        .btn-danger { background: transparent; border: 1px solid var(--btn-danger); color: var(--btn-danger); }
        .btn-danger:hover { background: var(--btn-danger); color: #fff; }
        .console-wrap { position: relative; }
        .console { background: var(--console-bg); border: 1px solid var(--border); border-radius: 14px; padding: 1.2rem; font-family: 'Courier New', monospace; font-size: 0.85rem; color: #a5f3fc; direction: ltr; text-align: left; max-height: 250px; overflow-y: auto; white-space: pre-wrap; }
        .footer { margin-top: 1.5rem; text-align: center; font-size: 0.78rem; color: var(--text-muted); }
    </style>
</head>
<body>
    <div class="dashboard">
        <div class="top-bar">
            <div class="brand">👑 Bale Bot 3.1 Relay Engine <span style="font-size:0.75rem; background:rgba(56,189,248,0.15); padding:3px 8px; border-radius:8px;">v${VERSION}</span></div>
            <button class="theme-toggle" onclick="toggleTheme()" id="themeBtn">🌓 تغییر حالت تم</button>
        </div>

        <div class="grid">
            <div class="card">
                <div class="label">🌐 آدرس ورکر کلودفلر (واسطه)</div>
                <div class="value">${baseUrl}</div>
            </div>
            <div class="card">
                <div class="label">👤 شناسه مجاز ادمین (چت بله)</div>
                <div class="value">${adminId}</div>
            </div>
            <div class="card">
                <div class="label">📦 مخزن متصل گیت‌هاب</div>
                <div class="value">${repo || "مخزن اصلی"}</div>
            </div>
            <div class="card">
                <div class="label">🔑 وضعیت توکن گیت‌هاب (PAT)</div>
                <div class="value">${patMasked}</div>
            </div>
        </div>

        <div class="buttons">
            <button class="btn btn-blue" onclick="setWebhook()">🔄 راه‌اندازی و ست وب‌هوک بله</button>
            <button class="btn btn-outline" style="border-color: #38bdf8;" onclick="testGithub()">🐙 تست اتصال گیت‌هاب</button>
            <button class="btn btn-outline" onclick="fetchLogs()">📊 استعلام وضعیت ربات (JSON)</button>
            <button class="btn btn-danger" onclick="deleteWebhook()">🗑 حذف وب‌هوک</button>
        </div>

        <div class="label" style="margin-bottom: 6px;">📋 خروجی زنده لاگ و وضعیت وب‌سرویس (JSON Output):</div>
        <div class="console-wrap">
            <pre class="console" id="logBox">// سیستم فعال است. برای بررسی توکن گیت‌هاب، روی «تست اتصال گیت‌هاب» کلیک کنید...</pre>
        </div>

        <div class="footer">Cloudflare Native Edge Runtime | Bale Bot 3.1 Relay Engine</div>
    </div>

    <script>
        function toggleTheme() {
            const cur = document.documentElement.getAttribute('data-theme');
            const target = cur === 'dark' ? 'light' : 'dark';
            document.documentElement.setAttribute('data-theme', target);
            localStorage.setItem('bale_theme', target);
        }
        const savedTheme = localStorage.getItem('bale_theme') || 'dark';
        document.documentElement.setAttribute('data-theme', savedTheme);

        async function testGithub() {
            const box = document.getElementById('logBox');
            box.textContent = '> در حال بررسی توکن و تست اتصال به گیت‌هاب...';
            try {
                const res = await fetch('/api/test-github');
                const data = await res.json();
                box.textContent = JSON.stringify(data, null, 2);
            } catch(e) {
                box.textContent = JSON.stringify({"error": String(e)}, null, 2);
            }
        }

        async function setWebhook() {
            const box = document.getElementById('logBox');
            box.textContent = '> در حال ارسال درخواست ست کردن Webhook به سرورهای بله...';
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
            box.textContent = '> در حال استعلام وضعیت ربات و وب‌هوک از بله...';
            try {
                const res = await fetch('/api/webhook-info');
                const data = await res.json();
                box.textContent = JSON.stringify(data, null, 2);
            } catch(e) {
                box.textContent = JSON.stringify({"error": String(e)}, null, 2);
            }
        }

        async function deleteWebhook() {
            const box = document.getElementById('logBox');
            box.textContent = '> در حال حذف وب‌هوک از بله...';
            try {
                const res = await fetch('/api/delete-webhook');
                const data = await res.json();
                box.textContent = JSON.stringify(data, null, 2);
            } catch(e) {{
                box.textContent = JSON.stringify({"error": String(e)}, null, 2);
            }}
        }
    </script>
</body>
</html>`;
}
