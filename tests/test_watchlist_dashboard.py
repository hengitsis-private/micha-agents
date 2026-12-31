"""בדיקות: סטאפ נגיעה בממוצע 150, רשימה אישית, גרדיאנט, ריכוך שערים."""
import numpy as np, pandas as pd
import config as C
from strategy.indicators import prepare
from strategy.setups import ma150_touch, ma150_touch_state
from strategy import watchlist, gradient
from jobs.grade import candidate_action, is_backtest_day
from datetime import datetime, timezone

def frame(prices, lows=None, highs=None):
    p = np.array(prices, dtype=float)
    idx = pd.bdate_range("2024-01-02", periods=len(p))
    return pd.DataFrame({"Open": p,
                         "High": np.array(highs, dtype=float) if highs is not None else p * 1.005,
                         "Low": np.array(lows, dtype=float) if lows is not None else p * 0.995,
                         "Close": p, "Volume": 2_000_000}, index=idx)

def pullback_to_ma150(trigger=True):
    """עלייה ארוכה, אז ירידה חזרה לממוצע 150. מחזיר df מוכן עם אינדיקטורים."""
    up = np.linspace(50, 170, 280)
    down = np.linspace(170, 138, 12)
    prices = list(up) + list(down)
    df = frame(prices)
    d, sl, sh = prepare(df)
    ma = float(d.ma150.iloc[-1])
    # מכוונים את היום האחרון: נגיעה בממוצע, סגירה מעליו
    df.iloc[-1, df.columns.get_loc("Close")] = ma * 1.004
    df.iloc[-1, df.columns.get_loc("Low")] = ma * 0.999
    df.iloc[-1, df.columns.get_loc("Open")] = ma * 1.001
    if trigger:
        df.iloc[-1, df.columns.get_loc("High")] = ma * 1.006
        df.iloc[-2, df.columns.get_loc("High")] = ma * 1.002   # סגירה מעל שיא אתמול
    else:
        df.iloc[-1, df.columns.get_loc("High")] = ma * 1.005
        df.iloc[-2, df.columns.get_loc("High")] = ma * 1.02    # עדיין לא חזרה למעלה
    return prepare(df)

def test_ma150_touch_trigger():
    d, sl, sh = pullback_to_ma150(trigger=True)
    i = len(d) - 1
    assert ma150_touch_state(d, i) == "trigger"
    s = ma150_touch(d, i, sl, sh)
    assert s is not None and s["type"] == "נגיעה בממוצע 150"
    assert s["stop"] < s["entry"] < s["tp1"] <= s["tp2"]

def test_ma150_touch_brewing():
    d, sl, sh = pullback_to_ma150(trigger=False)
    i = len(d) - 1
    assert ma150_touch_state(d, i) == "brewing"
    assert ma150_touch(d, i, sl, sh) is None

def test_ma150_touch_rejected_below_average():
    d, sl, sh = prepare(frame(np.linspace(170, 60, 300)))
    assert ma150_touch_state(d, len(d) - 1) is None

def test_personal_watchlist_config(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)   # fallback לקונפיג, בלי DB אמיתי
    rows = watchlist.personal()
    assert len(rows) == 30 and len(rows) <= C.PERSONAL_WATCHLIST_MAX
    assert "BRK-B" in [r["ticker"] for r in rows]  # yfinance format, display BRK.B
    nvo = [r for r in rows if r["ticker"] == "NVO"]
    assert nvo and nvo[0]["status"] == "watching" and "LLY" in nvo[0].get("note", "")
    assert all(r.get("desc") for r in rows)  # תיאור עברי לכל מניה
    held = [r["ticker"] for r in rows if r["status"] == "held"]
    assert held == ["GOOGL", "AVGO", "NVDA", "ABT"]   # IBIT נמכרה 31.12.2026

def test_analyze_held_and_warning_states():
    meta = dict(ticker="TEST", status="held", sector="x")
    row = watchlist.analyze(meta, frame(np.linspace(50, 150, 300)))
    assert row["state"] == "held" and row["dist150_pct"] > 0 and row["atr_pct"] > 0
    meta = dict(ticker="TEST", status="watching", sector="x")
    row = watchlist.analyze(meta, frame(np.linspace(150, 60, 300)))
    assert row["state"] == "warning" and row["warning"] is True   # מתחת לממוצע 150, בלי שערי גילוי
    assert "TEST" in watchlist.format_row(row)

def test_analyze_brewing_has_planned_setup():
    d, _, _ = pullback_to_ma150(trigger=False)
    meta = dict(ticker="TEST", status="watching", sector="x")
    row = watchlist.analyze(meta, d.drop(columns=[c for c in d.columns
                                                  if c not in ("Open", "High", "Low", "Close", "Volume")]))
    assert row["state"] in ("brewing", "trigger")
    assert row["setup"] and row["setup"]["stop"] < row["setup"]["entry"] < row["setup"]["tp1"]

def test_gradient_red_orange_green():
    stop, entry, tp1, tp2 = 90.0, 100.0, 120.0, 140.0
    assert gradient.position_score(85, stop, entry, tp1, tp2) == 0.0          # מתחת לסטופ: אדום
    assert gradient.color(92, stop, entry, tp1, tp2)["hue"] < 25              # רחוק מתחת לכניסה
    entry_hue = gradient.color(entry, stop, entry, tp1, tp2)["hue"]
    assert 40 <= entry_hue <= 60                                               # כתום-צהוב בכניסה
    assert gradient.color(110, stop, entry, tp1, tp2)["hue"] > entry_hue      # מתקרב ליעד: ירוק יותר
    assert gradient.position_score(tp1, stop, entry, tp1, tp2) == 0.8
    assert gradient.position_score(tp2, stop, entry, tp1, tp2) == 1.0
    scores = [gradient.position_score(p, stop, entry, tp1, tp2) for p in range(85, 145, 5)]
    assert scores == sorted(scores)                                            # מונוטוני
    assert gradient.color(100, None, entry, tp1) is None                       # בלי סטאפ אין צבע

def test_softened_gates():
    assert candidate_action("A", "נדחה") == "save"        # backtest ייעוצי, לא וטו
    assert candidate_action("B", "אין מספיק מידע") == "save"
    assert candidate_action("C", "מאושר") == "summary"    # דרגה C בסיכום, לא נזרקת

def test_backtest_weekly_day():
    friday = datetime(2027, 1, 1, tzinfo=timezone.utc)    # יום שישי
    assert friday.weekday() == C.BT_WEEKDAY and is_backtest_day(friday)
    assert not is_backtest_day(datetime(2027, 1, 4, tzinfo=timezone.utc))  # שני

def test_dashboard_tradingview_link():
    from dashboard.app import PAGE
    assert "https://www.tradingview.com/chart/?symbol=" in PAGE
    assert 'target="_blank"' in PAGE and 'rel="noopener"' in PAGE

def test_dashboard_token_login_flow(monkeypatch):
    import dashboard.app as dash
    monkeypatch.setenv("DASHBOARD_TOKEN", "secret-test-token")
    client = dash.app.test_client()

    # בלי טוקן: הדף מפנה למסך כניסה עם שדה טוקן, ה-API נשאר 401
    r = client.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith("/login")
    r = client.get("/login")
    assert r.status_code == 200 and 'name="token"' in r.get_data(as_text=True)
    assert 'type="password"' in r.get_data(as_text=True)
    assert client.get("/api/watchlist").status_code == 401

    # טוקן שגוי: שגיאה בעברית, בלי cookie ובלי לחשוף את הטוקן
    r = client.post("/login", data={"token": "wrong"})
    assert r.status_code == 401 and "הטוקן שגוי" in r.get_data(as_text=True)
    assert "secret-test-token" not in r.get_data(as_text=True)
    assert dash.COOKIE_NAME not in (r.headers.get("Set-Cookie") or "")

    # טוקן נכון: הפניה לדשבורד + cookie HttpOnly, בלי הטוקן עצמו בערך
    r = client.post("/login", data={"token": "secret-test-token"},
                    base_url="https://example.test")
    assert r.status_code == 302 and r.headers["Location"].endswith("/")
    cookie = r.headers.get("Set-Cookie") or ""
    assert dash.COOKIE_NAME in cookie and "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie and "Secure" in cookie
    assert "secret-test-token" not in cookie

    # ה-cookie פותח את הדף ואת ה-API (payload מדומה, בלי רשת)
    monkeypatch.setattr(dash, "build_payload", lambda: {"rows": []})
    dash.CACHE.update(at=0.0, payload=None)
    assert client.get("/", base_url="https://example.test").status_code == 200
    assert client.get("/api/watchlist", base_url="https://example.test").status_code == 200

    # יציאה מוחקת את ה-cookie וחוזרים למסך הכניסה
    r = client.post("/logout", base_url="https://example.test")
    assert r.status_code == 302 and r.headers["Location"].endswith("/login")
    assert client.get("/", base_url="https://example.test").status_code == 302

def test_dashboard_header_and_query_token_still_work(monkeypatch):
    import dashboard.app as dash
    monkeypatch.setenv("DASHBOARD_TOKEN", "secret-test-token")
    client = dash.app.test_client()
    assert client.get("/?token=secret-test-token").status_code == 200
    assert client.get("/", headers={"X-Dashboard-Token": "secret-test-token"}).status_code == 200
    assert client.get("/?token=nope").status_code == 302

def test_dashboard_no_token_configured_open(monkeypatch):
    import dashboard.app as dash
    monkeypatch.delenv("DASHBOARD_TOKEN", raising=False)
    client = dash.app.test_client()
    assert client.get("/").status_code == 200
    assert client.get("/login").status_code == 302
