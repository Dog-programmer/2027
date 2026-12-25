# ==============================================================================
# 3X-UI Sanaei Web Core Engine v3.8.5
# Replicated for Cloudflare Python Workers
# ==============================================================================
from workers import WorkerEntrypoint, Response

HTML_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>3X-UI | MHSanaei Edition</title>
    <style>
        :root {
            --bg-body: #0d1117;
            --bg-sidebar: #13171f;
            --bg-card: #181d27;
            --bg-input: #10141c;
            --border-color: #262c38;
            --text-main: #f0f6fc;
            --text-muted: #8b949e;
            --accent-blue: #1677ff;
            --accent-green: #238636;
            --accent-hover: #1f6feb;
            --danger: #f85149;
        }

        * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
        body { background-color: var(--bg-body); color: var(--text-main); height: 100vh; overflow: hidden; display: flex; font-size: 13px; }

        /* سایدبار (منوی کناری 3X-UI) */
        .sidebar {
            width: 210px; background-color: var(--bg-sidebar); border-right: 1px solid var(--border-color);
            display: flex; flex-direction: column; justify-content: space-between; flex-shrink: 0; user-select: none;
        }
        .sidebar-brand {
            padding: 18px 16px; display: flex; align-items: center; justify-content: space-between;
            font-size: 18px; font-weight: 800; letter-spacing: 0.5px;
        }
        .sidebar-brand .icons { display: flex; gap: 8px; font-size: 13px; color: var(--text-muted); cursor: pointer; }
        .search-box {
            margin: 0 12px 10px 12px; background: var(--bg-input); border: 1px solid var(--border-color);
            border-radius: 6px; padding: 6px 10px; display: flex; align-items: center; justify-content: space-between;
            color: var(--text-muted); font-size: 11px;
        }
        .search-box kbd { background: #21262d; padding: 1px 4px; border-radius: 4px; font-size: 10px; }
        .sidebar-menu { list-style: none; padding: 0 8px; overflow-y: auto; flex: 1; }
        .menu-item {
            display: flex; align-items: center; gap: 10px; padding: 9px 12px; margin-bottom: 2px;
            border-radius: 6px; color: var(--text-muted); cursor: pointer; transition: 0.2s; font-weight: 500;
        }
        .menu-item:hover { color: var(--text-main); background: rgba(255,255,255,0.04); }
        .menu-item.active { background: var(--accent-blue); color: #fff; }
        .menu-item svg { width: 16px; height: 16px; fill: currentColor; }
        .sidebar-footer { padding: 12px 16px; border-top: 1px solid var(--border-color); font-size: 12px; color: var(--text-muted); }

        /* محتوای اصلی */
        .main-content { flex: 1; display: flex; flex-direction: column; overflow: hidden; background: var(--bg-body); }

        /* نوار بالای صفحه (Header) */
        .topbar {
            padding: 10px 20px; border-bottom: 1px solid var(--border-color);
            display: flex; justify-content: space-between; align-items: center; background: var(--bg-sidebar);
        }
        .status-pill {
            display: inline-flex; align-items: center; gap: 8px; background: rgba(35, 134, 54, 0.15);
            border: 1px solid rgba(35, 134, 54, 0.4); color: #3fb950; padding: 4px 10px; border-radius: 20px; font-size: 11px; font-weight: 600;
        }
        .status-pill .dot { width: 6px; height: 6px; background: #3fb950; border-radius: 50%; box-shadow: 0 0 8px #3fb950; }
        .topbar-actions { display: flex; gap: 6px; }
        .btn-action {
            background: #21262d; border: 1px solid var(--border-color); color: var(--text-main);
            padding: 5px 10px; border-radius: 6px; cursor: pointer; font-size: 11px; display: inline-flex; align-items: center; gap: 5px;
            transition: 0.2s;
        }
        .btn-action:hover { background: #30363d; border-color: #8b949e; }
        .btn-action.btn-blue { border-color: var(--accent-blue); color: #58a6ff; }

        /* صفحات و اسکرول بار */
        .page-scroll { flex: 1; overflow-y: auto; padding: 16px 20px; }

        /* شبکه کارت‌های Overview (دقیقاً مشابه تصویر اول) */
        .metrics-grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 14px; }
        .card-metric {
            background: var(--bg-card); border: 1px solid var(--border-color); border-radius: 8px; padding: 14px;
            display: flex; flex-direction: column; justify-content: space-between; position: relative;
        }
        .card-metric .header { display: flex; align-items: center; gap: 6px; color: var(--accent-blue); font-size: 11px; font-weight: 600; }
        .card-metric .val { font-size: 26px; font-weight: 800; margin: 8px 0 4px 0; color: #fff; }
        .card-metric .sub { font-size: 11px; color: var(--text-muted); }
        .mini-chart { width: 100%; height: 35px; margin-top: 8px; }

        /* کارت سرعت و اتصالات */
        .speed-grid { display: grid; grid-template-columns: 2fr 1fr; gap: 14px; margin-bottom: 14px; }
        .chart-card { background: var(--bg-card); border: 1px solid var(--border-color); border-radius: 8px; padding: 16px; }
        .chart-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
        .chart-header .title { font-size: 11px; font-weight: 700; color: var(--text-muted); text-transform: uppercase; }
        .chart-stats-row { display: flex; gap: 24px; margin-top: 12px; border-top: 1px solid rgba(255,255,255,0.06); padding-top: 10px; font-size: 11px; }

        /* کارت‌های ردیف سوم */
        .bottom-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }

        /* صفحه اینباندها (Inbounds) */
        #inboundsView { display: none; }
        .inbound-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px; }
        .btn-add {
            background: var(--accent-blue); color: #fff; border: none; padding: 7px 16px;
            border-radius: 6px; font-size: 12px; font-weight: 600; cursor: pointer; display: flex; align-items: center; gap: 6px;
        }
        .btn-add:hover { background: var(--accent-hover); }
        .inbounds-table {
            width: 100%; border-collapse: collapse; background: var(--bg-card);
            border: 1px solid var(--border-color); border-radius: 8px; overflow: hidden;
        }
        .inbounds-table th, .inbounds-table td { padding: 12px 14px; text-align: left; border-bottom: 1px solid var(--border-color); }
        .inbounds-table th { background: rgba(0,0,0,0.2); color: var(--text-muted); font-size: 11px; font-weight: 600; }

        /* مودال افزودن اینباند (Add Inbound Modal - دقیقاً مانند تصویر دوم) */
        .modal-overlay {
            position: fixed; inset: 0; background: rgba(0, 0, 0, 0.75); z-index: 100;
            display: none; align-items: center; justify-content: center; backdrop-filter: blur(4px);
        }
        .modal-container {
            width: 580px; max-width: 95vw; background: #161b22; border: 1px solid #30363d;
            border-radius: 10px; box-shadow: 0 16px 36px rgba(0,0,0,0.6); overflow: hidden; display: flex; flex-direction: column;
        }
        .modal-header {
            padding: 14px 20px; border-bottom: 1px solid #30363d; display: flex; justify-content: space-between; align-items: center;
        }
        .modal-header h3 { font-size: 14px; font-weight: 700; }
        .modal-header .close-btn { background: none; border: none; color: var(--text-muted); font-size: 18px; cursor: pointer; }
        .modal-header .close-btn:hover { color: #fff; }

        .modal-tabs { display: flex; border-bottom: 1px solid #30363d; padding: 0 16px; background: #12161c; }
        .modal-tab {
            padding: 10px 14px; font-size: 12px; color: var(--text-muted); cursor: pointer; border-bottom: 2px solid transparent; font-weight: 500;
        }
        .modal-tab.active { color: var(--accent-blue); border-bottom-color: var(--accent-blue); }

        .modal-body { padding: 16px 20px; max-height: 65vh; overflow-y: auto; }
        .form-row {
            display: grid; grid-template-columns: 160px 1fr; align-items: center; margin-bottom: 14px;
            font-size: 12px; gap: 10px;
        }
        .form-row label { color: var(--text-main); font-weight: 500; }
        .form-row input[type="text"], .form-row input[type="number"], .form-row select {
            width: 100%; padding: 7px 10px; background: var(--bg-input); border: 1px solid var(--border-color);
            border-radius: 6px; color: #fff; font-size: 12px; outline: none;
        }
        .form-row input:focus, .form-row select:focus { border-color: var(--accent-blue); }

        /* سوییچ تافل Toggle */
        .toggle-switch { position: relative; width: 38px; height: 20px; display: inline-block; }
        .toggle-switch input { opacity: 0; width: 0; height: 0; }
        .toggle-slider {
            position: absolute; cursor: pointer; inset: 0; background-color: #30363d;
            border-radius: 20px; transition: .2s;
        }
        .toggle-slider:before {
            position: absolute; content: ""; height: 14px; width: 14px; left: 3px; bottom: 3px;
            background-color: white; border-radius: 50%; transition: .2s;
        }
        input:checked + .toggle-slider { background-color: var(--accent-blue); }
        input:checked + .toggle-slider:before { transform: translateX(18px); }

        .modal-footer {
            padding: 12px 20px; border-top: 1px solid #30363d; background: #12161c;
            display: flex; justify-content: flex-end; gap: 8px;
        }
        .btn-cancel { background: #21262d; border: 1px solid var(--border-color); color: #fff; padding: 6px 14px; border-radius: 6px; cursor: pointer; }
        .btn-create { background: var(--accent-blue); border: none; color: #fff; padding: 6px 16px; border-radius: 6px; cursor: pointer; font-weight: 600; }

        /* صفحه لاگین */
        #loginScreen {
            position: fixed; inset: 0; background: var(--bg-body); z-index: 200;
            display: flex; align-items: center; justify-content: center;
        }
        .login-card {
            width: 340px; background: var(--bg-card); border: 1px solid var(--border-color);
            border-radius: 10px; padding: 28px; text-align: center;
        }
        .login-card h2 { margin-bottom: 20px; font-weight: 800; }
        .login-input {
            width: 100%; padding: 10px; margin-bottom: 12px; background: var(--bg-input);
            border: 1px solid var(--border-color); border-radius: 6px; color: #fff; outline: none;
        }
        .login-btn {
            width: 100%; padding: 10px; background: var(--accent-blue); border: none;
            border-radius: 6px; color: #fff; font-weight: 600; cursor: pointer;
        }
    </style>
</head>
<body>

    <!-- صفحه لاگین با پسورد ۱۲۳۴ -->
    <div id="loginScreen">
        <div class="login-card">
            <h2>3X-UI LOGIN</h2>
            <input type="text" id="username" class="login-input" value="admin" placeholder="Username">
            <input type="password" id="password" class="login-input" placeholder="Password (1234)">
            <button class="login-btn" onclick="handleLogin()">Log In</button>
        </div>
    </div>

    <!-- سایدبار منوی چپ -->
    <aside class="sidebar">
        <div>
            <div class="sidebar-brand">
                <span>3X-UI</span>
                <div class="icons">
                    <span>🚀</span><span>🔔</span><span>❤️</span><span>🌙</span>
                </div>
            </div>
            <div class="search-box">
                <span>Search...</span>
                <kbd>Ctrl K</kbd>
            </div>
            <ul class="sidebar-menu">
                <li class="menu-item active" onclick="switchTab('overview')">
                    <svg viewBox="0 0 24 24"><path d="M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z"/></svg>
                    Overview
                </li>
                <li class="menu-item" onclick="switchTab('inbounds')">
                    <svg viewBox="0 0 24 24"><path d="M19 9h-4V3H9v6H5l7 7 7-7zM5 18v2h14v-2H5z"/></svg>
                    Inbounds
                </li>
                <li class="menu-item">
                    <svg viewBox="0 0 24 24"><path d="M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"/></svg>
                    Clients
                </li>
                <li class="menu-item">
                    <svg viewBox="0 0 24 24"><path d="M4 6h16v12H4z"/></svg>
                    Nodes
                </li>
                <li class="menu-item">
                    <svg viewBox="0 0 24 24"><path d="M19.14 12.94c.04-.3.06-.61.06-.94 0-.32-.02-.64-.07-.94l2.03-1.58c.18-.14.23-.41.12-.61l-1.92-3.32c-.12-.22-.37-.29-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54c-.04-.24-.24-.41-.48-.41h-3.84c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96c-.22-.08-.47 0-.59.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58c-.05.3-.09.63-.09.94s.02.64.07.94l-2.03 1.58c-.18.14-.23.41-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32c.12-.22.07-.47-.12-.61l-2.01-1.58zM12 15.6c-1.98 0-3.6-1.62-3.6-3.6s1.62-3.6 3.6-3.6 3.6 1.62 3.6 3.6-1.62 3.6-3.6 3.6z"/></svg>
                    Panel Settings
                </li>
            </ul>
        </div>
        <div>
            <div class="menu-item" style="color:var(--danger)" onclick="logout()">
                <svg viewBox="0 0 24 24"><path d="M10.09 15.59L11.5 17l5-5-5-5-1.41 1.41L12.67 11H3v2h9.67l-2.58 2.59zM19 3H5c-1.11 0-2 .9-2 2v4h2V5h14v14H5v-4H3v4c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2z"/></svg>
                Log Out
            </div>
            <div class="sidebar-footer">v3.8.5</div>
        </div>
    </aside>

    <!-- پنل اصلی -->
    <main class="main-content">
        <!-- نوار بالایی -->
        <header class="topbar">
            <div style="display: flex; align-items: center; gap: 10px;">
                <div class="status-pill">
                    <span class="dot"></span>
                    <span>Xray · Running v26.9.9</span>
                </div>
                <span style="color: var(--text-muted); font-size: 11px;">v3.8.5</span>
            </div>
            <div class="topbar-actions">
                <button class="btn-action btn-blue" onclick="alert('Xray restarted!')">🔄 Restart</button>
                <button class="btn-action">⏹ Stop</button>
                <button class="btn-action">📑 Logs</button>
                <button class="btn-action">⚙️ Config</button>
                <button class="btn-action">📦 Backup & Restore</button>
                <button class="btn-action">📊 System History</button>
                <button class="btn-action">📈 Xray Metrics</button>
            </div>
        </header>

        <!-- بخش پیمایش داخلی -->
        <div class="page-scroll">
            
            <!-- نمای ۱: داشبورد Overview (دقیقاً بر اساس عکس اول) -->
            <section id="overviewView">
                <div class="metrics-grid-4">
                    <div class="card-metric">
                        <div class="header">⏱️ CPU</div>
                        <div class="val" id="cpuVal">38.2 %</div>
                        <div class="sub">8 Cores / 16T • 3.30 GHz</div>
                        <canvas id="cpuMiniChart" class="mini-chart"></canvas>
                    </div>
                    <div class="card-metric">
                        <div class="header">💾 RAM</div>
                        <div class="val">54.2 %</div>
                        <div class="sub">17.03 GB / 31.42 GB</div>
                        <canvas id="ramMiniChart" class="mini-chart"></canvas>
                    </div>
                    <div class="card-metric">
                        <div class="header">⇆ SWAP</div>
                        <div class="val">9.8 %</div>
                        <div class="sub">478.60 MB / 4.75 GB</div>
                        <canvas id="swapMiniChart" class="mini-chart"></canvas>
                    </div>
                    <div class="card-metric">
                        <div class="header">🗄️ STORAGE</div>
                        <div class="val">3.2 %</div>
                        <div class="sub">29.73 GB / 931.50 GB</div>
                        <canvas id="storageMiniChart" class="mini-chart"></canvas>
                    </div>
                </div>

                <div class="speed-grid">
                    <div class="chart-card">
                        <div class="chart-header">
                            <span class="title">Overall Speed</span>
                            <span style="font-size:11px; color:var(--text-muted);">
                                ↑ Upload <b style="color:#58a6ff" id="upVal">21.84 KB/s</b> &nbsp;&nbsp; ↓ Download <b style="color:#3fb950" id="downVal">8.05 KB/s</b>
                            </span>
                        </div>
                        <canvas id="speedChart" style="width:100%; height:130px;"></canvas>
                        <div class="chart-stats-row">
                            <div><span style="color:var(--text-muted);">SENT:</span> <b>398.22 MB</b></div>
                            <div><span style="color:var(--text-muted);">RECEIVED:</span> <b>7.71 GB</b></div>
                            <div><span style="color:var(--text-muted);">AVG OVER WINDOW:</span> ↑ 82.50 KB/s ↓ 4.17 KB/s</div>
                        </div>
                    </div>

                    <div class="chart-card">
                        <div class="chart-header">
                            <span class="title">Connection Stats</span>
                        </div>
                        <div style="font-size: 26px; font-weight:800; margin-bottom: 4px;">500 <span style="font-size:12px; font-weight:normal; color:var(--text-muted);">open sockets</span></div>
                        <div style="font-size:11px; margin-bottom: 8px;">
                            <span style="color:#58a6ff;">— TCP <b>369</b></span> &nbsp;&nbsp;
                            <span style="color:#8b949e;">— UDP <b>131</b></span>
                        </div>
                        <canvas id="connChart" style="width:100%; height:95px;"></canvas>
                    </div>
                </div>

                <div class="bottom-grid">
                    <div class="chart-card">
                        <div class="chart-header"><span class="title">🕒 Uptime</span></div>
                        <div style="display:flex; gap:30px;">
                            <div><div style="color:var(--text-muted); font-size:10px;">XRAY</div><b>3m</b></div>
                            <div><div style="color:var(--text-muted); font-size:10px;">OS</div><b>3d 11h</b></div>
                        </div>
                    </div>
                    <div class="chart-card">
                        <div class="chart-header"><span class="title">📑 Panel</span></div>
                        <div style="display:flex; gap:30px;">
                            <div><div style="color:var(--text-muted); font-size:10px;">RAM</div><b>125.86 MB</b></div>
                            <div><div style="color:var(--text-muted); font-size:10px;">THREADS</div><b>34</b></div>
                        </div>
                    </div>
                    <div class="chart-card">
                        <div class="chart-header"><span class="title">🌐 IP Addresses</span></div>
                        <div style="font-family:monospace; color:#58a6ff; font-size:12px;">198.51.100.24 • 2001:db8::1</div>
                    </div>
                </div>
            </section>

            <!-- نمای ۲: بخش اینباندها (Inbounds) -->
            <section id="inboundsView">
                <div class="inbound-header">
                    <h2>Inbounds List</h2>
                    <button class="btn-add" onclick="toggleInboundModal(true)">+ Add Inbound</button>
                </div>
                <table class="inbounds-table">
                    <thead>
                        <tr>
                            <th>Status</th>
                            <th>Remark</th>
                            <th>Protocol</th>
                            <th>Port</th>
                            <th>Traffic (Down / Up)</th>
                            <th>Expire Date</th>
                            <th>Action</th>
                        </tr>
                    </thead>
                    <tbody id="inboundsBody">
                        <tr>
                            <td><span style="color:#3fb950">● Active</span></td>
                            <td>Abbas-King-Vless</td>
                            <td><span style="background:#21262d; padding:2px 6px; border-radius:4px;">vless</span></td>
                            <td>22995</td>
                            <td>12.4 GB / 840 MB</td>
                            <td>Unlimited</td>
                            <td><button class="btn-action" style="color:var(--danger)">Delete</button></td>
                        </tr>
                    </tbody>
                </table>
            </section>

        </div>
    </main>

    <!-- پنجره پاپ‌آپ Add Inbound (دقیقاً برابر تصویر دوم) -->
    <div class="modal-overlay" id="inboundModal">
        <div class="modal-container">
            <div class="modal-header">
                <h3>Add Inbound</h3>
                <button class="close-btn" onclick="toggleInboundModal(false)">&times;</button>
            </div>
            
            <div class="modal-tabs">
                <div class="modal-tab active">Basics</div>
                <div class="modal-tab">Protocol</div>
                <div class="modal-tab">Stream</div>
                <div class="modal-tab">Security</div>
                <div class="modal-tab">Sniffing</div>
                <div class="modal-tab">Advanced</div>
            </div>

            <div class="modal-body">
                <div class="form-row">
                    <label>Enabled</label>
                    <label class="toggle-switch">
                        <input type="checkbox" checked id="inboundEnabled">
                        <span class="toggle-slider"></span>
                    </label>
                </div>

                <div class="form-row">
                    <label>Remark</label>
                    <input type="text" id="inboundRemark" placeholder="Optional remark name">
                </div>

                <div class="form-row">
                    <label>Deploy to</label>
                    <select>
                        <option>Local panel</option>
                    </select>
                </div>

                <div class="form-row">
                    <label>Protocol</label>
                    <select id="inboundProto">
                        <option value="vless">vless</option>
                        <option value="vmess">vmess</option>
                        <option value="trojan">trojan</option>
                        <option value="shadowsocks">shadowsocks</option>
                    </select>
                </div>

                <div class="form-row">
                    <label>Address 🛈</label>
                    <input type="text" placeholder="Leave blank to listen on all IPs">
                </div>

                <div class="form-row">
                    <label>Share address strategy 🛈</label>
                    <select>
                        <option>Node address</option>
                    </select>
                </div>

                <div class="form-row">
                    <label>Subscription sort order 🛈</label>
                    <input type="number" value="1">
                </div>

                <div class="form-row">
                    <label>Exclude from subscriptions 🛈</label>
                    <label class="toggle-switch">
                        <input type="checkbox">
                        <span class="toggle-slider"></span>
                    </label>
                </div>

                <div class="form-row">
                    <label>Disable XTLS flow 🛈</label>
                    <label class="toggle-switch">
                        <input type="checkbox">
                        <span class="toggle-slider"></span>
                    </label>
                </div>

                <div class="form-row">
                    <label>Port</label>
                    <input type="number" id="inboundPort" value="22995">
                </div>

                <div class="form-row">
                    <label>Total Flow</label>
                    <input type="number" value="0">
                </div>

                <div class="form-row">
                    <label>Traffic Reset</label>
                    <select>
                        <option>Never</option>
                        <option>Monthly</option>
                    </select>
                </div>

                <div class="form-row">
                    <label>Duration</label>
                    <input type="text" placeholder="YYYY-MM-DD">
                </div>
            </div>

            <div class="modal-footer">
                <button class="btn-cancel" onclick="toggleInboundModal(false)">Close</button>
                <button class="btn-create" onclick="saveInbound()">Create</button>
            </div>
        </div>
    </div>

    <!-- لاجیک فرانت‌اند و چارت‌های شبیه‌ساز -->
    <script>
        // احراز هویت با رمز 1234
        function handleLogin() {
            const p = document.getElementById('password').value;
            if (p === '1234') {
                document.getElementById('loginScreen').style.display = 'none';
                localStorage.setItem('3x_auth', 'true');
                initCharts();
            } else {
                alert('Invalid Password! Use 1234');
            }
        }

        function logout() {
            localStorage.removeItem('3x_auth');
            location.reload();
        }

        if (localStorage.getItem('3x_auth') === 'true') {
            document.getElementById('loginScreen').style.display = 'none';
            window.addEventListener('DOMContentLoaded', initCharts);
        }

        // جابجایی تب‌ها
        function switchTab(tab) {
            document.querySelectorAll('.menu-item').forEach(m => m.classList.remove('active'));
            if(tab === 'overview') {
                event.currentTarget.classList.add('active');
                document.getElementById('overviewView').style.display = 'block';
                document.getElementById('inboundsView').style.display = 'none';
            } else if(tab === 'inbounds') {
                event.currentTarget.classList.add('active');
                document.getElementById('overviewView').style.display = 'none';
                document.getElementById('inboundsView').style.display = 'block';
            }
        }

        // کنترل پاپ‌آپ Add Inbound
        function toggleInboundModal(show) {
            document.getElementById('inboundModal').style.display = show ? 'flex' : 'none';
        }

        function saveInbound() {
            const remark = document.getElementById('inboundRemark').value || 'New-Inbound';
            const proto = document.getElementById('inboundProto').value;
            const port = document.getElementById('inboundPort').value || '20000';
            
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td><span style="color:#3fb950">● Active</span></td>
                <td>${remark}</td>
                <td><span style="background:#21262d; padding:2px 6px; border-radius:4px;">${proto}</span></td>
                <td>${port}</td>
                <td>0 B / 0 B</td>
                <td>Unlimited</td>
                <td><button class="btn-action" style="color:var(--danger)" onclick="this.closest('tr').remove()">Delete</button></td>
            `;
            document.getElementById('inboundsBody').appendChild(tr);
            toggleInboundModal(false);
        }

        // موتور رسم گراف‌های زنده بدون کتابخانه خارجی (سبک و 60 فریم)
        function initCharts() {
            const speedC = document.getElementById('speedChart');
            const connC = document.getElementById('connChart');
            if(!speedC) return;

            const sCtx = speedC.getContext('2d');
            const cCtx = connC.getContext('2d');

            let speedHistory = Array(45).fill(10);

            setInterval(() => {
                // آپدیت اسپایک‌های سرعت مانند عکس اول
                let spike = Math.random() > 0.85 ? Math.random() * 90 + 30 : Math.random() * 8 + 2;
                speedHistory.push(spike);
                speedHistory.shift();

                speedC.width = speedC.parentElement.clientWidth - 32;
                speedC.height = 130;

                sCtx.clearRect(0,0,speedC.width, speedC.height);
                sCtx.beginPath();
                sCtx.strokeStyle = '#1677ff';
                sCtx.lineWidth = 2;

                const step = speedC.width / (speedHistory.length - 1);
                speedHistory.forEach((val, i) => {
                    const y = speedC.height - (val * 1.1);
                    if(i === 0) sCtx.moveTo(0, y);
                    else sCtx.lineTo(i * step, y);
                });
                sCtx.stroke();

                // تغییرات تصادفی متن بالا
                document.getElementById('upVal').innerText = (Math.random() * 30 + 10).toFixed(2) + " KB/s";
                document.getElementById('downVal').innerText = (Math.random() * 15 + 4).toFixed(2) + " KB/s";
                document.getElementById('cpuVal').innerText = (Math.random() * 10 + 32).toFixed(1) + " %";

                // رسم گراف اتصالات
                connC.width = connC.parentElement.clientWidth - 32;
                connC.height = 95;
                cCtx.clearRect(0,0,connC.width, connC.height);
                cCtx.beginPath();
                cCtx.strokeStyle = '#58a6ff';
                cCtx.lineWidth = 1.5;
                for(let i=0; i<30; i++) {
                    const cy = 40 + Math.sin(i*0.4 + Date.now()*0.005)*15;
                    if(i===0) cCtx.moveTo(0, cy);
                    else cCtx.lineTo(i * (connC.width/29), cy);
                }
                cCtx.stroke();
            }, 1000);
        }
    </script>
</body>
</html>
"""

class Default(WorkerEntrypoint):
    """
    هندلر رسمی کلودفلر ورکرز برای تحویل صفر تا صد محیط 3X-UI
    """
    async def fetch(self, request):
        return Response(
            HTML_CONTENT,
            headers={
                "Content-Type": "text/html; charset=utf-8",
                "Cache-Control": "no-cache"
            }
        )
