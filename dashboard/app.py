"""דשבורד רשימת המעקב האישית. קריאה בלבד, בלי פעולות מסחר.
הרצה מקומית: python -m dashboard.app  (http://localhost:8080)
Railway: שירות נפרד מאותו ריפו, קובץ הגדרות dashboard/railway.toml, דומיין חינמי *.up.railway.app.
אם מוגדר DASHBOARD_TOKEN, בעלייה מוצג מסך כניסה עם שדה טוקן; אחרי אימות
נשמר cookie חתום (HttpOnly) ל-30 יום. נתמכים גם ?token=... וכותרת
X-Dashboard-Token, לתאימות לאחור."""
import hashlib, hmac, os, time
from datetime import datetime, timezone
from flask import Flask, jsonify, make_response, redirect, request, abort
import config as C
from core import data
from strategy import watchlist, gradient

app = Flask(__name__)
CACHE = {"at": 0.0, "payload": None}
CACHE_SECONDS = 300          # רענון אוטומטי כל 5 דקות
COOKIE_NAME = "dashboard_auth"
COOKIE_MAX_AGE = 30 * 24 * 60 * 60   # 30 יום

def _expected_token():
    return os.getenv("DASHBOARD_TOKEN") or ""

def _cookie_value(token):
    # הערך ב-cookie הוא HMAC של הטוקן, לא הטוקן עצמו; החלפת הטוקן מבטלת cookies ישנים.
    return hmac.new(token.encode(), b"dashboard-auth-v1", hashlib.sha256).hexdigest()

def _valid_token(candidate):
    token = _expected_token()
    return bool(token) and bool(candidate) and hmac.compare_digest(candidate, token)

def _authorized():
    token = _expected_token()
    if not token:
        return True
    if _valid_token(request.args.get("token")):
        return True
    if _valid_token(request.headers.get("X-Dashboard-Token")):
        return True
    cookie = request.cookies.get(COOKIE_NAME) or ""
    return bool(cookie) and hmac.compare_digest(cookie, _cookie_value(token))

def _is_https():
    return request.is_secure or request.headers.get("X-Forwarded-Proto") == "https"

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
        return redirect("/login")
    return PAGE

@app.get("/login")
def login_page():
    if _authorized():
        return redirect("/")
    return LOGIN_PAGE

@app.post("/login")
def login_submit():
    if not _expected_token():
        return redirect("/")
    if not _valid_token(request.form.get("token", "")):
        return make_response(LOGIN_PAGE_ERROR, 401)
    resp = make_response(redirect("/"))
    resp.set_cookie(COOKIE_NAME, _cookie_value(_expected_token()),
                    max_age=COOKIE_MAX_AGE, path="/", httponly=True,
                    samesite="Lax", secure=_is_https())
    return resp

@app.post("/logout")
def logout():
    resp = make_response(redirect("/login"))
    resp.delete_cookie(COOKIE_NAME, path="/", httponly=True,
                       samesite="Lax", secure=_is_https())
    return resp

LOGIN_PAGE = r"""<!doctype html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>כניסה — רשימת מעקב</title>
<style>
  :root{--bg:#0b1220;--card:#131c2e;--line:#24314d;--text:#e8eef7;--muted:#93a4bd;
        --blue:#4c8dff;--red:#ff9a9e}
  *{box-sizing:border-box} body{margin:0;background:var(--bg);color:var(--text);
    font-family:"Heebo","Segoe UI",system-ui,sans-serif;display:grid;place-items:center;
    min-height:100vh;padding:20px}
  form{background:var(--card);border:1px solid var(--line);border-radius:16px;
    padding:28px 26px;width:min(380px,100%)}
  h1{font-size:21px;margin:0 0 6px} p{color:var(--muted);font-size:13.5px;line-height:1.6;margin:0 0 18px}
  label{display:block;font-size:13.5px;margin-bottom:7px}
  input{width:100%;background:var(--bg);color:var(--text);border:1px solid var(--line);
    border-radius:10px;padding:12px 14px;font-size:16px;direction:ltr;text-align:left}
  input:focus{outline:2px solid var(--blue);border-color:var(--blue)}
  button{width:100%;background:var(--blue);color:#fff;border:0;border-radius:10px;
    padding:12px;font-size:16px;cursor:pointer;margin-top:16px}
  .err{color:var(--red);font-size:13.5px;margin-top:14px}
</style>
</head>
<body>
<form method="post" action="/login">
  <h1>רשימת מעקב אישית</h1>
  <p>הזן את טוקן הגישה של הדשבורד. אחרי כניסה מוצלחת הדפדפן יזכור אותך ל-30 יום.</p>
  <label for="token">טוקן גישה</label>
  <input id="token" name="token" type="password" autocomplete="current-password"
         autofocus required>
  <button type="submit">כניסה</button>
  <!--ERROR-->
</form>
</body>
</html>"""

LOGIN_PAGE_ERROR = LOGIN_PAGE.replace(
    "<!--ERROR-->",
    '<div class="err" role="alert">הטוקן שגוי, נסה שוב.</div>')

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
  <div style="display:flex;gap:8px">
    <button id="refresh">רענון עכשיו</button>
    <form method="post" action="/logout" style="margin:0">
      <button type="submit" style="background:transparent;border:1px solid var(--line);color:var(--muted)">יציאה</button>
    </form>
  </div>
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
