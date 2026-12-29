"""דשבורד רשימת המעקב האישית. קריאה בלבד, בלי פעולות מסחר.
הרצה מקומית: python -m dashboard.app  (http://localhost:8080)
Railway: שירות נפרד מאותו ריפו, קובץ הגדרות dashboard/railway.toml, דומיין חינמי *.up.railway.app.
אם מוגדר DASHBOARD_TOKEN, נדרש ?token=... או כותרת X-Dashboard-Token."""
import os, time
from datetime import datetime, timezone
from flask import Flask, jsonify, request, abort
import config as C
from core import data
from strategy import watchlist, gradient

app = Flask(__name__)
CACHE = {"at": 0.0, "payload": None}
CACHE_SECONDS = 300          # רענון אוטומטי כל 5 דקות

def _authorized():
    token = os.getenv("DASHBOARD_TOKEN")
    if not token:
        return True
    return request.args.get("token") == token or request.headers.get("X-Dashboard-Token") == token

def build_payload():
    metas = watchlist.personal()
    frames = data.daily_many([m["ticker"] for m in metas], C.SCAN_PERIOD)
    rows, sources = [], set()
    for meta in metas:
        live, src = None, None
        try:
            q = data.quote(meta["ticker"])
            live, src = q["last"], q["src"]
            sources.add(src)
        except Exception:
            pass                       # נופלים לסגירה האחרונה
        row = watchlist.analyze(meta, frames.get(meta["ticker"]), live_price=live)
        row["price_src"] = src or "close"
        s = row.get("setup")
        row["gradient"] = gradient.color(row.get("price"), s["stop"], s["entry"],
                                         s["tp1"], s["tp2"]) if s else None
        rows.append(row)
    return dict(rows=rows, sources=sorted(sources),
                updated_at=datetime.now(timezone.utc).isoformat(),
                held=sum(1 for r in rows if r["state"] == "held"),
                triggers=sum(1 for r in rows if r["state"] == "trigger"),
                brewing=sum(1 for r in rows if r["state"] == "brewing"),
                warnings=sum(1 for r in rows if r.get("warning")))

@app.get("/api/watchlist")
def api_watchlist():
    if not _authorized():
        abort(401)
    force = request.args.get("refresh") == "1"
    if force or CACHE["payload"] is None or time.time() - CACHE["at"] > CACHE_SECONDS:
        CACHE["payload"] = build_payload()
        CACHE["at"] = time.time()
    return jsonify(CACHE["payload"])

@app.get("/healthz")
def healthz():
    return jsonify(ok=True)

@app.get("/")
def index():
    if not _authorized():
        abort(401)
    return PAGE

PAGE = r"""<!doctype html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>רשימת מעקב — חוקי מיכה</title>
<style>
  :root{--bg:#0b1220;--card:#131c2e;--line:#24314d;--text:#e8eef7;--muted:#93a4bd;
        --green:#2fbf71;--red:#e5484d;--amber:#f5a524;--blue:#4c8dff}
  *{box-sizing:border-box} body{margin:0;background:var(--bg);color:var(--text);
    font-family:"Heebo","Segoe UI",system-ui,sans-serif}
  header{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;
    padding:18px 20px 6px;max-width:1180px;margin:auto}
  h1{font-size:22px;margin:0} .sub{color:var(--muted);font-size:13px;margin-top:4px}
  button{background:var(--blue);color:#fff;border:0;border-radius:10px;padding:10px 18px;
    font-size:15px;cursor:pointer} button:disabled{opacity:.55;cursor:wait}
  .chips{display:flex;gap:8px;flex-wrap:wrap;padding:10px 20px;max-width:1180px;margin:auto}
  .chip{background:var(--card);border:1px solid var(--line);border-radius:999px;
    padding:5px 13px;font-size:13px;color:var(--muted)} .chip b{color:var(--text)}
  main{max-width:1180px;margin:auto;padding:6px 20px 26px;display:grid;gap:12px}
  .card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px;
    border-inline-start:5px solid var(--line)}
  .row{display:flex;flex-wrap:wrap;gap:10px;align-items:baseline;justify-content:space-between}
  .ticker{font-size:20px;font-weight:700;letter-spacing:.4px}
  .tv{color:var(--blue);font-size:12.5px;text-decoration:none;margin-inline-start:8px;
    border:1px solid var(--line);border-radius:999px;padding:2px 10px;vertical-align:middle}
  .tv:hover{border-color:var(--blue)}
  .sector{color:var(--muted);font-size:12px;margin-inline-start:8px}
  .price{font-size:20px;font-weight:600} .chg{font-size:14px;margin-inline-start:8px}
  .up{color:var(--green)} .down{color:var(--red)}
  .badge{border-radius:999px;padding:3px 11px;font-size:12.5px;font-weight:600}
  .b-held{background:#1d3a5f;color:#9cc2ff}.b-trigger{background:#123d27;color:#5eeaa0}
  .b-brewing{background:#3d2f10;color:#ffc95e}.b-warning{background:#3d1719;color:#ff9a9e}
  .b-watching{background:#232f47;color:#aebdd4}
  .desc{color:var(--muted);font-size:13.5px;line-height:1.55;margin-top:6px}
  .meta{display:flex;flex-wrap:wrap;gap:16px;color:var(--muted);font-size:13px;margin-top:8px}
  .meta b{color:var(--text);font-weight:600}
  .setup{margin-top:10px;font-size:13.5px}
  .bar{position:relative;height:12px;border-radius:999px;margin-top:14px;
    background:linear-gradient(to left,#e5484d,#f76b15 30%,#ffd60a 42%,#7ee787 75%,#1a9e54)}
  .marker{position:absolute;top:-4px;width:3px;height:20px;background:#fff;border-radius:2px;
    box-shadow:0 0 0 1px rgba(0,0,0,.45)}
  .labels{display:flex;justify-content:space-between;color:var(--muted);font-size:11.5px;margin-top:5px}
  footer{max-width:1180px;margin:auto;padding:0 20px 30px;color:var(--muted);font-size:12px;line-height:1.7}
  .err{color:#ff9a9e}
</style>
</head>
<body>
<header>
  <div><h1>רשימת מעקב אישית</h1><div class="sub" id="updated">טוען…</div></div>
  <button id="refresh">רענון עכשיו</button>
</header>
<div class="chips" id="chips"></div>
<main id="list"></main>
<footer>
  צבע הכרטיס והסרגל: אדום = רחוק מתחת לכניסה או בהפסד, כתום/צהוב = במחיר הכניסה או מעט מעליו,
  ירוק מתחזק ככל שמתקרבים ליעד 1 וליעד 2. הסמן הלבן הוא המחיר הנוכחי בין הסטופ ליעד 2.<br>
  ניהול סטאפ רב-יומי: סטופ רק עולה, אף פעם לא יורד. אחרי יעד 1 מממשים חצי, הסטופ עולה לכניסה
  והיתרה נגררת. היעדים קבועים ממדידת התבנית ולא מזיזים אותם כי המחיר מתקרב.
  עצירת זמן: 10 ימי מסחר בלי יעד 1 ויוצאים.<br>
  <span id="src"></span> נתון תוך-יומי מ-Alpaca IEX או yfinance הוא פיד חלקי, לא כל הבורסות.
  כלי עזר בלבד, לא ייעוץ השקעות. ההחלטה והביצוע של חן.
</footer>
<script>
const token = new URLSearchParams(location.search).get("token");
const api = r => "/api/watchlist" + (r || token ? "?" + [r && "refresh=1", token && "token=" + token].filter(Boolean).join("&") : "");
const fmt = (x, d=2) => x == null ? "—" : Number(x).toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});
const signed = x => x == null ? "—" : (x > 0 ? "+" : "") + fmt(x, 1) + "%";
function markerPct(r){
  const s = r.setup; if(!s) return null;
  const lo = s.stop, hi = s.tp2;
  return Math.max(0, Math.min(100, (r.price - lo) / (hi - lo) * 100));
}
function card(r){
  const g = r.gradient, pct = markerPct(r);
  const border = g ? `border-inline-start-color:${g.css};background:linear-gradient(90deg,${g.soft},transparent 55%),var(--card)` : "";
  const s = r.setup;
  return `<section class="card" style="${border}">
    <div class="row">
      <div><span class="ticker">${r.display || r.ticker}</span><a class="tv" target="_blank" rel="noopener"
        href="https://www.tradingview.com/chart/?symbol=${r.ticker.replace("-", ".")}">גרף TradingView ↗</a><span class="sector">${r.sector || ""}</span>
        <span class="badge b-${r.state}">${r.state_he}${r.warning && r.state !== "warning" ? " ⚠" : ""}</span></div>
      <div><span class="price">$${fmt(r.price)}</span>
        <span class="chg ${r.change_pct >= 0 ? "up" : "down"}">${signed(r.change_pct)}</span></div>
    </div>
    ${r.desc ? `<div class="desc">${r.desc}</div>` : ""}
    ${r.error ? `<div class="meta err">${r.error}</div>` : `
    <div class="meta">
      <span>ממוצע 150 <b>$${fmt(r.ma150)}</b></span>
      <span>מרחק <b>${signed(r.dist150_pct)}</b> (${fmt(r.dist150_atr,1)} ATR)</span>
      <span>ATR <b>${fmt(r.atr_pct,1)}%</b> ביום</span>
      ${r.note ? `<span>${r.note}</span>` : ""}
      ${s ? `<span>${s.type}${s.planned ? " (מתוכנן)" : ""}${s.letter ? " · דרגה " + s.letter : ""}</span>` : "<span>אין סטאפ פעיל</span>"}
    </div>
    ${s ? `<div class="setup">כניסה <b>$${fmt(s.entry)}</b> · סטופ <b>$${fmt(s.stop)}</b> ·
      יעד 1 <b>$${fmt(s.tp1)}</b> · יעד 2 <b>$${fmt(s.tp2)}</b>
      ${s.rr ? "· R:R " + fmt(s.rr,1) : ""} · סיכון ${fmt(s.risk_pct,1)}%</div>
    <div class="bar"><div class="marker" style="inset-inline-start:calc(${pct}% - 1px)"></div></div>
    <div class="labels"><span>סטופ $${fmt(s.stop)}</span><span>כניסה $${fmt(s.entry)}</span>
      <span>יעד 1 $${fmt(s.tp1)}</span><span>יעד 2 $${fmt(s.tp2)}</span></div>` : ""}`}
  </section>`;
}
async function load(refresh){
  const btn = document.getElementById("refresh");
  btn.disabled = true; btn.textContent = "מרענן…";
  try{
    const res = await fetch(api(refresh));
    if(!res.ok) throw new Error(res.status);
    const d = await res.json();
    document.getElementById("list").innerHTML = d.rows.map(card).join("");
    document.getElementById("chips").innerHTML =
      `<span class="chip">מוחזקות <b>${d.held}</b></span><span class="chip">טריגר <b>${d.triggers}</b></span>` +
      `<span class="chip">מתבשל <b>${d.brewing}</b></span><span class="chip">אזהרות <b>${d.warnings}</b></span>` +
      `<span class="chip">סך הכל <b>${d.rows.length}/50</b></span>`;
    document.getElementById("updated").textContent =
      "עודכן " + new Date(d.updated_at).toLocaleTimeString("he-IL") + " · רענון אוטומטי כל 5 דקות";
    document.getElementById("src").textContent = "מקור מחיר: " + (d.sources.join(", ") || "סגירה אחרונה") + ".";
  }catch(e){
    document.getElementById("updated").innerHTML = `<span class="err">הרענון נכשל (${e.message})</span>`;
  }finally{ btn.disabled = false; btn.textContent = "רענון עכשיו"; }
}
document.getElementById("refresh").onclick = () => load(true);
load(false);
setInterval(() => load(false), 5 * 60 * 1000);
</script>
</body>
</html>"""

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8080")))
