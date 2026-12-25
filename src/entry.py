# ==============================================================================
# Abbas King Server - Datacenter Core Engine v1.0 (Modern Cloudflare Runtime)
# Framework: Cloudflare Workers Native Python SDK (WorkerEntrypoint)
# ==============================================================================
from workers import WorkerEntrypoint, Response

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>دیتاسنتر بین‌المللی عباس کینگ سرور | Abbas King Server</title>
    <style>
        :root {
            --bg-base: #0f0f0f;
            --bg-card: rgba(24, 24, 27, 0.75);
            --primary: #ff0033;
            --accent: #3ea6ff;
            --text-main: #f1f1f1;
            --text-dim: #aaaaaa;
            --border: rgba(255, 255, 255, 0.1);
        }
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif; }
        body { background: var(--bg-base); color: var(--text-main); overflow-x: hidden; min-height: 100vh; position: relative; }
        
        /* پس زمینه سه بعدی فوق سبک با عملکرد 60FPS بدون افت سرعت */
        #canvas3d {
            position: fixed; top: 0; left: 0; width: 100vw; height: 100vh;
            z-index: 0; pointer-events: none; opacity: 0.65;
        }

        /* هدر به سبک یوتوب */
        header {
            position: sticky; top: 0; z-index: 50; display: flex; align-items: center; justify-content: space-between;
            padding: 10px 24px; background: rgba(15, 15, 15, 0.85); backdrop-filter: blur(12px); border-bottom: 1px solid var(--border);
        }
        .logo-box { display: flex; align-items: center; gap: 12px; font-size: 1.25rem; font-weight: 900; color: #fff; }
        .logo-badge { background: var(--primary); padding: 4px 10px; border-radius: 6px; font-size: 0.85rem; letter-spacing: 1px; }
        
        .search-bar { display: flex; width: 40%; max-width: 500px; }
        .search-bar input {
            width: 100%; padding: 8px 16px; background: #121212; border: 1px solid #303030;
            color: #fff; border-radius: 0 20px 20px 0; outline: none; font-size: 0.9rem;
        }
        .search-bar button {
            background: #222; border: 1px solid #303030; border-right: none; padding: 8px 18px;
            color: #aaa; border-radius: 20px 0 0 20px; cursor: pointer;
        }

        .auth-actions button {
            background: transparent; color: var(--accent); border: 1px solid var(--accent);
            padding: 6px 16px; border-radius: 18px; font-weight: 600; cursor: pointer; transition: 0.3s;
        }
        .auth-actions button:hover { background: var(--accent); color: #000; }

        /* سایدبار و طرح اصلی */
        .layout { display: flex; position: relative; z-index: 10; min-height: calc(100vh - 60px); }
        aside {
            width: 240px; padding: 16px 12px; background: rgba(15, 15, 15, 0.7);
            border-left: 1px solid var(--border); backdrop-filter: blur(8px);
        }
        .menu-item {
            display: flex; align-items: center; gap: 14px; padding: 12px; border-radius: 10px;
            color: var(--text-main); text-decoration: none; font-size: 0.95rem; cursor: pointer; margin-bottom: 4px; transition: 0.2s;
        }
        .menu-item:hover, .menu-item.active { background: rgba(255, 255, 255, 0.1); }
        .menu-item svg { width: 20px; height: 20px; fill: currentColor; }

        main { flex: 1; padding: 24px 32px; overflow-y: auto; }

        /* شبکه کارت‌های سرور */
        .section-title { font-size: 1.5rem; margin-bottom: 20px; font-weight: 800; display: flex; align-items: center; gap: 10px; }
        .server-grid {
            display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 20px;
        }
        .server-card {
            background: var(--bg-card); border: 1px solid var(--border); border-radius: 14px;
            overflow: hidden; backdrop-filter: blur(10px); transition: transform 0.25s, border-color 0.25s;
            cursor: pointer; display: flex; flex-direction: column;
        }
        .server-card:hover { transform: translateY(-5px); border-color: rgba(255, 255, 255, 0.3); }
        .card-thumb {
            height: 140px; background: linear-gradient(135deg, #1e1e24 0%, #2a0845 100%);
            display: flex; align-items: center; justify-content: center; position: relative;
        }
        .card-thumb .badge {
            position: absolute; top: 10px; right: 10px; background: rgba(0, 0, 0, 0.75);
            padding: 4px 8px; border-radius: 4px; font-size: 0.75rem; border: 1px solid var(--border);
        }
        .card-info { padding: 14px; display: flex; flex-direction: column; gap: 8px; }
        .card-title { font-size: 1.05rem; font-weight: bold; }
        .card-meta { font-size: 0.85rem; color: var(--text-dim); display: flex; justify-content: space-between; }
        .buy-btn {
            margin-top: 10px; background: #fff; color: #000; border: none; padding: 8px;
            border-radius: 8px; font-weight: bold; cursor: pointer; transition: 0.2s;
        }
        .buy-btn:hover { background: #ddd; }

        /* مودال لاگین */
        .modal {
            position: fixed; inset: 0; background: rgba(0,0,0,0.8); z-index: 100;
            display: none; align-items: center; justify-content: center; backdrop-filter: blur(5px);
        }
        .modal-box {
            background: #18181b; border: 1px solid var(--border); padding: 30px;
            border-radius: 16px; width: 100%; max-width: 380px; text-align: center;
        }
        .modal-box h2 { margin-bottom: 16px; }
        .input-group { margin-bottom: 15px; text-align: right; }
        .input-group label { display: block; font-size: 0.85rem; margin-bottom: 6px; color: var(--text-dim); }
        .input-group input {
            width: 100%; padding: 10px; background: #09090b; border: 1px solid #333;
            color: #fff; border-radius: 8px; outline: none;
        }
        .login-submit {
            width: 100%; padding: 12px; background: var(--primary); color: #fff;
            border: none; border-radius: 8px; font-weight: bold; cursor: pointer;
        }

        /* پنل مدیریت و ترافیک لحظه‌ای */
        #adminView { display: none; }
        .metrics-bar { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 24px; }
        .metric-box { background: var(--bg-card); border: 1px solid var(--border); padding: 16px; border-radius: 12px; }
        .metric-box .label { font-size: 0.85rem; color: var(--text-dim); }
        .metric-box .value { font-size: 1.8rem; font-weight: 900; margin-top: 6px; color: var(--accent); }
        .chart-container {
            background: var(--bg-card); border: 1px solid var(--border); border-radius: 14px;
            padding: 20px; height: 350px; display: flex; flex-direction: column;
        }
        #trafficCanvas { width: 100%; height: 260px; }
    </style>
</head>
<body>
    <canvas id="canvas3d"></canvas>

    <header>
        <div class="logo-box">
            <svg style="width:28px;height:28px;fill:#ff0033" viewBox="0 0 24 24"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
            <span>عباس کینگ سرور</span>
            <span class="logo-badge">PRO v1.0</span>
        </div>
        <div class="search-bar">
            <input type="text" placeholder="جستجو میان دیتاسنترها...">
            <button>
                <svg style="width:16px;height:16px;fill:#aaa" viewBox="0 0 24 24"><path d="M15.5 14h-.79l-.28-.27A6.471 6.471 0 0 0 16 9.5 6.5 6.5 0 1 0 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z"/></svg>
            </button>
        </div>
        <div class="auth-actions">
            <button id="authBtn" onclick="toggleModal(true)">ورود به پنل مدیریت</button>
        </div>
    </header>

    <div class="layout">
        <aside>
            <div class="menu-item active" onclick="switchView('catalog')">
                <svg viewBox="0 0 24 24"><path d="M10 20v-6h4v6h5v-8h3L12 3 2 12h3v8z"/></svg>
                <span>ویترین سرورها</span>
            </div>
            <div class="menu-item" onclick="filterDatacenter('iran')">
                <svg viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-1 17.93c-3.95-.49-7-3.85-7-7.93 0-.62.08-1.21.21-1.79L9 15v1c0 1.1.9 2 2 2v1.93zm6.9-2.54c-.26-.81-1-1.39-1.9-1.39h-1v-3c0-.55-.45-1-1-1H8v-2h2c.55 0 1-.45 1-1V7h2c1.1 0 2-.9 2-2v-.41c2.93 1.19 5 4.06 5 7.41 0 2.08-.8 3.97-2.1 5.39z"/></svg>
                <span>دیتاسنترهای ایران</span>
            </div>
            <div class="menu-item" onclick="filterDatacenter('global')">
                <svg viewBox="0 0 24 24"><path d="M4 6H2v14c0 1.1.9 2 2 2h14v-2H4V6zm16-4H8c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H8V4h12v12z"/></svg>
                <span>دیتاسنترهای بین‌المللی</span>
            </div>
            <div id="adminMenuLink" class="menu-item" style="display:none;" onclick="switchView('admin')">
                <svg viewBox="0 0 24 24"><path d="M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z"/></svg>
                <span>مانیتورینگ ترافیک زنده</span>
            </div>
        </aside>

        <main>
            <section id="catalogView">
                <h2 class="section-title">⚡ سرورهای دیتاسنتر عباس کینگ</h2>
                <div class="server-grid" id="serversContainer"></div>
            </section>

            <section id="adminView">
                <h2 class="section-title">
                    <span style="color:var(--accent);">🛰️ مانیتورینگ ترافیک زنده (Realtime Telemetry)</span>
                </h2>
                <div class="metrics-bar">
                    <div class="metric-box">
                        <div class="label">پهنای باند لحظه‌ای شبکه</div>
                        <div class="value" id="liveBandwidth">2.14 Tbps</div>
                    </div>
                    <div class="metric-box">
                        <div class="label">درخواست بر ثانیه (RPS)</div>
                        <div class="value" id="liveRps">112,400</div>
                    </div>
                    <div class="metric-box">
                        <div class="label">پایداری سرورها (Uptime)</div>
                        <div class="value" style="color:#2ecc71;">99.99%</div>
                    </div>
                </div>
                <div class="chart-container">
                    <h3>نوسان ترافیک CDN زنده ورکرز</h3>
                    <canvas id="trafficCanvas"></canvas>
                </div>
            </section>
        </main>
    </div>

    <!-- پاپ‌آپ رمز ورود -->
    <div class="modal" id="loginModal">
        <div class="modal-box">
            <h2>ورود ادمین عباس کینگ</h2>
            <p style="font-size:0.85rem; color:#888; margin-bottom:15px;">رمز ورود پیش‌فرض: 1234</p>
            <div class="input-group">
                <label>نام کاربری</label>
                <input type="text" id="usernameInput" value="admin">
            </div>
            <div class="input-group">
                <label>رمز عبور</label>
                <input type="password" id="passwordInput" placeholder="رمز عبور">
            </div>
            <button class="login-submit" onclick="submitLogin()">ورود به پنل</button>
            <button style="margin-top:10px; background:transparent; color:#888; border:none; cursor:pointer;" onclick="toggleModal(false)">انصراف</button>
        </div>
    </div>

    <script>
        const DATACENTERS = [
            { id: 1, name: "دیتاسنتر اختصاصی امنیتی سپاه", loc: "تهران - زیرساخت نظامی", type: "iran", ping: "2ms", bw: "100 Gbps", tag: "فوق امنیتی" },
            { id: 2, name: "دیتاسنتر برج میلاد آسیاتک", loc: "تهران - برج میلاد", type: "iran", ping: "1ms", bw: "40 Gbps", tag: "پرترافیک" },
            { id: 3, name: "دیتاسنتر بومهن / زیرساخت امام خمینی", loc: "تهران - بومهن", type: "iran", ping: "4ms", bw: "80 Gbps", tag: "ملی" },
            { id: 4, name: "دیتاسنتر مخابرات انقلاب", loc: "تهران - مرکز انقلاب", type: "iran", ping: "3ms", bw: "20 Gbps", tag: "پایدار" },
            { id: 5, name: "دیتاسنتر شیراز - پارس آنلاین", loc: "فارس - شیراز", type: "iran", ping: "8ms", bw: "10 Gbps", tag: "جنوب کشور" },
            { id: 6, name: "دیتاسنتر تبریز - شاتل", loc: "آذربایجان شرقی", type: "iran", ping: "9ms", bw: "10 Gbps", tag: "شمال غرب" },
            { id: 7, name: "فرانکفورت (Hetzner FSN)", loc: "آلمان - فرانکفورت", type: "global", ping: "62ms", bw: "10 Gbps", tag: "اروپا" },
            { id: 8, name: "هلسینکی (Finland Cloud)", loc: "فنلاند - هلسینکی", type: "global", ping: "74ms", bw: "10 Gbps", tag: "ضد دیداس" },
            { id: 9, name: "سیلیکون ولی (Equinix SV1)", loc: "آمریکا - کالیفرنیا", type: "global", ping: "140ms", bw: "40 Gbps", tag: "بین‌الملل" },
            { id: 10, name: "توکیو (NTT Data)", loc: "ژاپن - توکیو", type: "global", ping: "180ms", bw: "20 Gbps", tag: "آسیا" }
        ];

        function renderCards(items) {
            document.getElementById('serversContainer').innerHTML = items.map(s => `
                <div class="server-card">
                    <div class="card-thumb">
                        <span class="badge">${s.tag}</span>
                        <svg style="width:48px;height:48px;fill:rgba(255,255,255,0.2)" viewBox="0 0 24 24"><path d="M4 6h16v4H4zm0 8h16v4H4z"/></svg>
                    </div>
                    <div class="card-info">
                        <div class="card-title">${s.name}</div>
                        <div class="card-meta">
                            <span>موقعیت: ${s.loc}</span>
                            <span style="color:#2ecc71;">پینگ: ${s.ping}</span>
                        </div>
                        <div class="card-meta">
                            <span>پهنای باند: ${s.bw}</span>
                            <span style="color:#f39c12;">وضعیت: 100% فعال</span>
                        </div>
                        <button class="buy-btn" onclick="alert('سرور با موفقیت در دیتاسنتر [${s.name}] رزرو شد.')">خرید و تحویل آنی</button>
                    </div>
                </div>
            `).join('');
        }
        renderCards(DATACENTERS);

        function filterDatacenter(type) {
            switchView('catalog');
            renderCards(DATACENTERS.filter(d => d.type === type));
        }

        function switchView(view) {
            document.getElementById('catalogView').style.display = (view === 'catalog') ? 'block' : 'none';
            document.getElementById('adminView').style.display = (view === 'admin') ? 'block' : 'none';
        }

        function toggleModal(show) {
            document.getElementById('loginModal').style.display = show ? 'flex' : 'none';
        }

        function submitLogin() {
            const pass = document.getElementById('passwordInput').value;
            if (pass === '1234') {
                alert('خوش آمدید عباس کینگ! دسترسی مدیریت آزاد شد.');
                toggleModal(false);
                document.getElementById('adminMenuLink').style.display = 'flex';
                document.getElementById('authBtn').innerText = 'خروج';
                document.getElementById('authBtn').onclick = () => location.reload();
                switchView('admin');
                startTrafficMonitor();
            } else {
                alert('رمز نادرست است! رمز ورود 1234 می‌باشد.');
            }
        }

        // موتور سه بعدی برداری و تعاملی Canvas
        const canvas = document.getElementById('canvas3d');
        const ctx = canvas.getContext('2d');
        let points = [];
        function resize() { canvas.width = window.innerWidth; canvas.height = window.innerHeight; }
        window.addEventListener('resize', resize);
        resize();

        for (let i = 0; i < 70; i++) {
            points.push({
                x: Math.random() * window.innerWidth,
                y: Math.random() * window.innerHeight,
                vx: (Math.random() - 0.5) * 0.7,
                vy: (Math.random() - 0.5) * 0.7
            });
        }

        function animate3D() {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            ctx.fillStyle = '#ff0033';
            ctx.strokeStyle = 'rgba(62, 166, 255, 0.12)';

            for (let i = 0; i < points.length; i++) {
                let p = points[i];
                p.x += p.vx; p.y += p.vy;
                if (p.x < 0 || p.x > canvas.width) p.vx *= -1;
                if (p.y < 0 || p.y > canvas.height) p.vy *= -1;

                ctx.beginPath();
                ctx.arc(p.x, p.y, 2, 0, Math.PI * 2);
                ctx.fill();

                for (let j = i + 1; j < points.length; j++) {
                    let p2 = points[j];
                    let d = Math.hypot(p.x - p2.x, p.y - p2.y);
                    if (d < 120) {
                        ctx.beginPath();
                        ctx.moveTo(p.x, p.y);
                        ctx.lineTo(p2.x, p2.y);
                        ctx.stroke();
                    }
                }
            }
            requestAnimationFrame(animate3D);
        }
        animate3D();

        // گراف زنده ترافیک شبکه دیتاسنتر
        let trafficData = Array(40).fill(120);
        function startTrafficMonitor() {
            const tCanvas = document.getElementById('trafficCanvas');
            const tCtx = tCanvas.getContext('2d');

            setInterval(() => {
                tCanvas.width = tCanvas.parentElement.clientWidth - 40;
                tCanvas.height = 240;

                const val = Math.floor(Math.random() * 90) + 110;
                trafficData.push(val);
                trafficData.shift();

                document.getElementById('liveBandwidth').innerText = (val / 70).toFixed(2) + " Tbps";
                document.getElementById('liveRps').innerText = (val * 720).toLocaleString();

                tCtx.clearRect(0, 0, tCanvas.width, tCanvas.height);
                tCtx.beginPath();
                tCtx.strokeStyle = '#3ea6ff';
                tCtx.lineWidth = 3;

                const step = tCanvas.width / (trafficData.length - 1);
                trafficData.forEach((v, i) => {
                    const y = tCanvas.height - (v * 0.9);
                    if (i === 0) tCtx.moveTo(0, y);
                    else tCtx.lineTo(i * step, y);
                });
                tCtx.stroke();
            }, 1000);
        }
    </script>
</body>
</html>
"""

class Default(WorkerEntrypoint):
    """
    استاندارد مدرن کلودفلر ورکرز با پایتون
    درخواست‌ها مستقیماً وارد متد fetch این کلاس می‌شوند.
    """
    async def fetch(self, request):
        return Response(
            HTML_TEMPLATE,
            headers={
                "Content-Type": "text/html; charset=utf-8",
                "Cache-Control": "no-cache",
                "X-Powered-By": "Abbas-King-Engine"
            }
        )
