"""
داشبورد وب ساده برای دیدن وضعیت اسکنر و الگوهای پیدا‌شده، بدون نیاز به تلگرام.
از Flask استفاده شده و state رو از ماژول state.py (که توسط لوپ اسکنر پر میشه) میخونه.
"""
from flask import Flask, jsonify, render_template_string

from . import config, state

app = Flask(__name__)

PAGE_TEMPLATE = """
<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>XT FVG Scanner</title>
<style>
  :root {
    --bg: #0a0d10;
    --panel: #11151a;
    --border: #1f262e;
    --text: #e7ebee;
    --muted: #7c8794;
    --bull: #17c785;
    --bear: #ec4356;
    --accent: #3d8bff;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: ui-monospace, SFMono-Regular, "JetBrains Mono", Menlo, Consolas, monospace;
    direction: rtl;
  }
  header {
    padding: 22px 28px;
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
  }
  header h1 {
    font-size: 17px;
    font-weight: 600;
    margin: 0;
    letter-spacing: 0.3px;
  }
  header h1 .dim { color: var(--muted); font-weight: 400; }
  .status-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    padding: 5px 10px;
    border-radius: 20px;
    border: 1px solid var(--border);
    color: var(--muted);
  }
  .dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: var(--bull);
    box-shadow: 0 0 8px var(--bull);
  }
  main { padding: 22px 28px 60px; max-width: 1100px; margin: 0 auto; }
  .stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px;
    margin-bottom: 22px;
  }
  .stat {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px 16px;
  }
  .stat .label { font-size: 11px; color: var(--muted); margin-bottom: 6px; }
  .stat .value { font-size: 19px; font-weight: 600; }
  .error-box {
    background: rgba(236,67,86,0.08);
    border: 1px solid rgba(236,67,86,0.35);
    color: #ff8b96;
    border-radius: 10px;
    padding: 12px 16px;
    font-size: 12.5px;
    margin-bottom: 20px;
    white-space: pre-wrap;
  }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  thead th {
    text-align: right;
    color: var(--muted);
    font-weight: 500;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    padding: 10px 12px;
    border-bottom: 1px solid var(--border);
  }
  tbody td {
    padding: 12px;
    border-bottom: 1px solid var(--border);
  }
  tbody tr:hover { background: rgba(255,255,255,0.02); }
  .symbol { font-weight: 700; }
  .dir-bull { color: var(--bull); font-weight: 600; }
  .dir-bear { color: var(--bear); font-weight: 600; }
  .empty {
    text-align: center;
    color: var(--muted);
    padding: 60px 20px;
    border: 1px dashed var(--border);
    border-radius: 12px;
    font-size: 13px;
  }
  footer {
    text-align: center;
    color: var(--muted);
    font-size: 11px;
    padding: 20px;
  }
</style>
</head>
<body>
  <header>
    <h1>XT <span class="dim">/</span> FVG Confluence Scanner <span class="dim">/</span> {{ timeframe }}</h1>
    <span class="status-pill"><span class="dot"></span> <span id="status-text">در حال اسکن...</span></span>
  </header>
  <main>
    <div class="stats">
      <div class="stat"><div class="label">نمادهای اسکن‌شده</div><div class="value" id="stat-symbols">-</div></div>
      <div class="stat"><div class="label">تعداد الگوی زنده</div><div class="value" id="stat-matches">-</div></div>
      <div class="stat"><div class="label">آخرین اسکن</div><div class="value" id="stat-lastscan">-</div></div>
      <div class="stat"><div class="label">مدت اسکن</div><div class="value" id="stat-duration">-</div></div>
      <div class="stat"><div class="label">تعداد دور اسکن</div><div class="value" id="stat-count">-</div></div>
    </div>

    <div id="error-box" class="error-box" style="display:none;"></div>

    <div id="table-wrap"></div>
  </main>
  <footer>داده‌ها مستقیم از API عمومی صرافی XT.com (بخش فیوچرز) خونده میشن — بروزرسانی خودکار هر ۱۰ ثانیه</footer>

<script>
function fmtTime(ts) {
  if (!ts) return '-';
  const d = new Date(ts * 1000);
  return d.toLocaleTimeString('fa-IR');
}

async function refresh() {
  try {
    const res = await fetch('/api/status');
    const data = await res.json();

    document.getElementById('stat-symbols').textContent = data.symbols_scanned ?? '-';
    document.getElementById('stat-matches').textContent = data.matches.length;
    document.getElementById('stat-lastscan').textContent = fmtTime(data.last_scan_finished_at);
    document.getElementById('stat-duration').textContent = data.last_scan_duration_seconds ? data.last_scan_duration_seconds + ' s' : '-';
    document.getElementById('stat-count').textContent = data.scan_count ?? '-';
    document.getElementById('status-text').textContent = 'آنلاین';

    const errBox = document.getElementById('error-box');
    if (data.last_error) {
      errBox.style.display = 'block';
      errBox.textContent = data.last_error;
    } else {
      errBox.style.display = 'none';
    }

    const wrap = document.getElementById('table-wrap');
    if (!data.matches || data.matches.length === 0) {
      wrap.innerHTML = '<div class="empty">فعلاً هیچ الگویی روی هیچ نمادی فعال نیست. به محض تشکیل، اینجا نمایش داده میشه.</div>';
      return;
    }

    let rows = data.matches.map(m => `
      <tr>
        <td class="symbol">${m.symbol_display}</td>
        <td class="${m.direction === 'bullish' ? 'dir-bull' : 'dir-bear'}">${m.direction === 'bullish' ? 'صعودی' : 'نزولی'}</td>
        <td>${m.overlap_low} - ${m.overlap_high}</td>
        <td>${m.fvg1_low} - ${m.fvg1_high}</td>
        <td>${m.fvg2_low} - ${m.fvg2_high}</td>
      </tr>
    `).join('');

    wrap.innerHTML = `
      <table>
        <thead>
          <tr>
            <th>نماد</th>
            <th>جهت</th>
            <th>محدوده همپوشانی</th>
            <th>FVG اول</th>
            <th>FVG دوم</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  } catch (e) {
    document.getElementById('status-text').textContent = 'خطا در دریافت وضعیت';
  }
}

refresh();
setInterval(refresh, 10000);
</script>
</body>
</html>
"""


@app.route("/")
def dashboard():
    return render_template_string(PAGE_TEMPLATE, timeframe=config.TIMEFRAME)


@app.route("/api/status")
def api_status():
    return jsonify(state.get_snapshot())


@app.route("/health")
def health():
    return "OK", 200
