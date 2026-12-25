# ==============================================================================
# Cloudflare Radar Style Network Analytics Dashboard
# Powered by Cloudflare Python Workers (WorkerEntrypoint)
# ==============================================================================
from workers import WorkerEntrypoint, Response

HTML_CONTENT = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Cloudflare Radar | Network Insights & Traffic Telemetry</title>
    <style>
        :root {
            --cf-orange: #f6821f;
            --cf-orange-hover: #faad3f;
            --bg-main: #131313;
            --bg-card: #1c1c1c;
            --bg-surface: #262626;
            --border: #333333;
            --text-primary: #ffffff;
            --text-secondary: #999999;
            --accent-green: #2ecc71;
            --accent-red: #e74c3c;
            --accent-blue: #3498db;
        }

        * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
        body { background-color: var(--bg-main); color: var(--text-primary); min-height: 100vh; display: flex; flex-direction: column; }

        /* نوار بالای صفحه به سبک کلودفلر */
        header {
            background-color: #1a1a1a; border-bottom: 1px solid var(--border);
            padding: 12px 24px; display: flex; justify-content: space-between; align-items: center; position: sticky; top: 0; z-index: 10;
        }
        .brand { display: flex; align-items: center; gap: 12px; font-size: 16px; font-weight: 700; }
        .brand svg { width: 32px; height: 32px; fill: var(--cf-orange); }
        .radar-badge { background: rgba(246, 130, 31, 0.15); color: var(--cf-orange); padding: 3px 8px; border-radius: 4px; font-size: 11px; font-weight: 600; }

        .time-range { display: flex; gap: 6px; }
        .time-btn {
            background: var(--bg-surface); border: 1px solid var(--border); color: var(--text-secondary);
            padding: 6px 12px; border-radius: 4px; font-size: 12px; cursor: pointer; transition: 0.2s;
        }
        .time-btn.active, .time-btn:hover { background: var(--cf-orange); color: #fff; border-color: var(--cf-orange); }

        /* طرح‌بندی محتوا */
        .container { flex: 1; max-width: 1300px; margin: 0 auto; width: 100%; padding: 24px; }
        .page-title { margin-bottom: 20px; }
        .page-title h1 { font-size: 24px; font-weight: 800; }
        .page-title p { color: var(--text-secondary); font-size: 13px; margin-top: 4px; }

        /* شبکه کارت‌های آماری */
        .metrics-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; margin-bottom: 24px; }
        .metric-card {
            background: var(--bg-card); border: 1px solid var(--border); border-radius: 8px;
            padding: 18px; position: relative; overflow: hidden;
        }
        .metric-card::before {
            content: ""; position: absolute; top: 0; left: 0; right: 0; height: 2px; background: var(--cf-orange);
        }
        .metric-title { font-size: 12px; color: var(--text-secondary); text-transform: uppercase; font-weight: 600; }
        .metric-value { font-size: 28px; font-weight: 800; margin: 10px 0 4px 0; }
        .metric-change { font-size: 12px; display: flex; align-items: center; gap: 4px; }
        .metric-change.up { color: var(--accent-green); }
        .metric-change.down { color: var(--accent-red); }

        /* بخش اصلی نمودارها */
        .charts-grid { display: grid; grid-template-columns: 2fr 1fr; gap: 20px; margin-bottom: 24px; }
        .chart-card {
            background: var(--bg-card); border: 1px solid var(--border); border-radius: 8px; padding: 20px;
            display: flex; flex-direction: column;
        }
        .chart-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
        .chart-header h3 { font-size: 15px; font-weight: 700; }

        /* کانواس نمودار زنده */
        #radarCanvas { width: 100%; height: 260px; }

        /* لیست وضعیت تهدیدات و پروتکل‌ها */
        .list-group { display: flex; flex-direction: column; gap: 12px; margin-top: 10px; }
        .list-item { display: flex; justify-content: space-between; align-items: center; font-size: 13px; }
        .bar-container { background: var(--bg-surface); height: 8px; border-radius: 4px; overflow: hidden; margin-top: 4px; }
        .bar-fill { height: 100%; border-radius: 4px; }

        /* فوتر */
        footer {
            border-top: 1px solid var(--border); padding: 16px 24px; text-align: center;
            font-size: 12px; color: var(--text-secondary); background: #1a1a1a; margin-top: auto;
        }
    </style>
</head>
<body>

    <!-- هدر کلودفلر رادار -->
    <header>
        <div class="brand">
            <svg viewBox="0 0 24 24">
                <path d="M18.8 9.5C18.2 5.9 15.1 3.1 11.4 3.1 8.5 3.1 6 4.7 4.8 7.2 2.1 7.6 0 9.9 0 12.8c0 3.2 2.6 5.8 5.8 5.8h12.6c3.1 0 5.6-2.5 5.6-5.6 0-2.8-2.1-5.1-4.9-5.5z"/>
            </svg>
            <span>Cloudflare Radar</span>
            <span class="radar-badge">NETWORK INSIGHTS</span>
        </div>
        <div class="time-range">
            <button class="time-btn active">Live</button>
            <button class="time-btn">24h</button>
            <button class="time-btn">7d</button>
            <button class="time-btn">30d</button>
        </div>
    </header>

    <div class="container">
        <div class="page-title">
            <h1>Global Network Traffic & Threat Telemetry</h1>
            <p>Real-time insights across Edge Workers, DDoS mitigation, and Internet protocols.</p>
        </div>

        <!-- کارت‌های آمار -->
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-title">HTTP Requests (24h)</div>
                <div class="metric-value" id="reqMetric">38.4 M</div>
                <div class="metric-change up">↑ +14.2% vs previous period</div>
            </div>
            <div class="metric-card">
                <div class="metric-title">Bandwidth Served</div>
                <div class="metric-value">1.94 TB</div>
                <div class="metric-change up">↑ +8.5% cache hit ratio</div>
            </div>
            <div class="metric-card">
                <div class="metric-title">Mitigated Threats / DDoS</div>
                <div class="metric-value" style="color:var(--cf-orange);" id="threatMetric">12,490</div>
                <div class="metric-change down">↓ 100% automatically absorbed</div>
            </div>
            <div class="metric-card">
                <div class="metric-title">Edge Latency (Global)</div>
                <div class="metric-value" style="color:var(--accent-green);">16 ms</div>
                <div class="metric-change up">● Optimal routing active</div>
            </div>
        </div>

        <!-- نمودار ترافیک رادار -->
        <div class="charts-grid">
            <div class="chart-card">
                <div class="chart-header">
                    <h3>Real-time HTTP Traffic & Mitigation (Requests/sec)</h3>
                    <span style="font-size:12px; color:var(--text-secondary);">Live Edge Sampling</span>
                </div>
                <canvas id="radarCanvas"></canvas>
            </div>

            <!-- بخش تحلیل پروتکل‌ها -->
            <div class="chart-card">
                <div class="chart-header">
                    <h3>Traffic Protocols & Security</h3>
                </div>
                <div class="list-group">
                    <div>
                        <div class="list-item">
                            <span>HTTP/3 (QUIC)</span>
                            <b>68.4%</b>
                        </div>
                        <div class="bar-container">
                            <div class="bar-fill" style="width: 68.4%; background: var(--cf-orange);"></div>
                        </div>
                    </div>

                    <div>
                        <div class="list-item">
                            <span>TLS 1.3 Encrypted</span>
                            <b>94.2%</b>
                        </div>
                        <div class="bar-container">
                            <div class="bar-fill" style="width: 94.2%; background: var(--accent-green);"></div>
                        </div>
                    </div>

                    <div>
                        <div class="list-item">
                            <span>IPv6 Adoption</span>
                            <b>42.1%</b>
                        </div>
                        <div class="bar-container">
                            <div class="bar-fill" style="width: 42.1%; background: var(--accent-blue);"></div>
                        </div>
                    </div>

                    <div>
                        <div class="list-item">
                            <span>Automated Bot Traffic</span>
                            <b>28.7%</b>
                        </div>
                        <div class="bar-container">
                            <div class="bar-fill" style="width: 28.7%; background: var(--accent-red);"></div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <footer>
        Cloudflare Radar Telemetry Engine • Running natively on Workers Python
    </footer>

    <!-- اسکریپت رسم نمودار پویا -->
    <script>
        const canvas = document.getElementById('radarCanvas');
        const ctx = canvas.getContext('2d');
        let points = Array(50).fill(60);

        function resizeCanvas() {
            canvas.width = canvas.parentElement.clientWidth - 40;
            canvas.height = 250;
        }
        window.addEventListener('resize', resizeCanvas);
        resizeCanvas();

        function renderRadarChart() {
            // شبیه‌سازی ورود ترافیک تصادفی برای تست
            const nextVal = Math.floor(Math.random() * 50) + 70;
            points.push(nextVal);
            points.shift();

            ctx.clearRect(0, 0, canvas.width, canvas.height);

            // ایجاد پس‌زمینه گرادیان نارنجی کلودفلر
            const gradient = ctx.createLinearGradient(0, 0, 0, canvas.height);
            gradient.addColorStop(0, "rgba(246, 130, 31, 0.35)");
            gradient.addColorStop(1, "rgba(246, 130, 31, 0.0)");

            ctx.beginPath();
            const step = canvas.width / (points.length - 1);
            points.forEach((val, i) => {
                const y = canvas.height - (val * 1.5);
                if (i === 0) ctx.moveTo(0, y);
                else ctx.lineTo(i * step, y);
            });

            ctx.lineTo(canvas.width, canvas.height);
            ctx.lineTo(0, canvas.height);
            ctx.fillStyle = gradient;
            ctx.fill();

            // رسم خط اصلی نمودار
            ctx.beginPath();
            points.forEach((val, i) => {
                const y = canvas.height - (val * 1.5);
                if (i === 0) ctx.moveTo(0, y);
                else ctx.lineTo(i * step, y);
            });
            ctx.strokeStyle = '#f6821f';
            ctx.lineWidth = 2.5;
            ctx.stroke();

            // خطوط گرید افقی
            ctx.strokeStyle = 'rgba(255, 255, 255, 0.05)';
            ctx.lineWidth = 1;
            for (let y = 50; y < canvas.height; y += 50) {
                ctx.beginPath();
                ctx.moveTo(0, y);
                ctx.lineTo(canvas.width, y);
                ctx.stroke();
            }
        }

        setInterval(renderRadarChart, 1000);
    </script>
</body>
</html>
"""

class Default(WorkerEntrypoint):
    """
    هندلر رسمی کلودفلر ورکرز برای تحویل تم کلودفلر رادار
    """
    async def fetch(self, request):
        return Response(
            HTML_CONTENT,
            headers={
                "Content-Type": "text/html; charset=utf-8",
                "Cache-Control": "no-cache",
                "X-Powered-By": "Cloudflare-Python-Worker"
            }
        )
