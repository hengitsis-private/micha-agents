"""רשימת מעקב אישית: מצב לכל מניה בלי שערי גילוי היקום.
מצבים: held (מוחזקת), brewing (מתבשל), trigger (טריגר), warning (אזהרה), watching (מעקב)."""
import numpy as np
import config as C
from core import personal as personal_config
from strategy.indicators import prepare
from strategy.setups import ma150_touch_state
from strategy import backtest
from strategy.grading import grade

STATE_HE = dict(held="מוחזקת", brewing="מתבשל", trigger="טריגר",
                warning="אזהרה", watching="מעקב")

def personal():
    """הרשימה האישית מ-Postgres (personal_config), עם fallback ל-config.py.
    מוחזקות קודם, חתוכה לתקרה של 50."""
    rows, _source = personal_config.load()
    return rows

def personal_with_source():
    """כמו personal(), עם מקור הנתונים ('db' או 'config') לדשבורד."""
    return personal_config.load()

def position_of(meta):
    """שדות הפוזיציה האמיתית מהקונפיג, או None אם אין פוזיציה רשומה."""
    pos = {k: meta.get(k) for k in personal_config.POSITION_FIELDS}
    if not any(pos.get(k) not in (None, "") for k in
               ("shares", "entry_price", "stop_price", "tp1", "tp2")):
        return None
    return pos

def analyze(meta, df, live_price=None):
    """meta: שורת קונפיג. df: נתונים יומיים. live_price: מחיר תוך-יומי אם יש.
    מחזיר שורת מצב לדוח ולדשבורד, כולל סטאפ אם קיים."""
    t = meta["ticker"]
    if df is None or len(df) < 160:
        return dict(ticker=t, display=meta.get("display") or t, note=meta.get("note", ""), desc=meta.get("desc", ""),
                    status=meta["status"], sector=meta.get("sector", ""),
                    position=position_of(meta),
                    state="warning", state_he=STATE_HE["warning"], error="אין מספיק נתונים")
    d, sl, sh = prepare(df)
    i = len(d) - 1
    r = d.iloc[i]
    close, prev = float(r.Close), float(d.Close.iloc[i - 1])
    price = float(live_price) if live_price else close
    ma150, atr = float(r.ma150), float(r.atr)
    setup = backtest.best_setup(d, sl, sh)
    touch = ma150_touch_state(d, i)
    dist_pct = (price / ma150 - 1) * 100 if ma150 else None
    dist_atr = (price - ma150) / atr if atr else None
    warning = bool(price < ma150 or (dist_atr is not None and dist_atr > 6)
                   or (dist_pct is not None and dist_pct > 20))
    if meta["status"] == "held":
        state = "held"
    elif setup or touch == "trigger":
        state = "trigger"
    elif touch == "brewing":
        state = "brewing"
    elif warning:
        state = "warning"
    else:
        state = "watching"
    row = dict(ticker=t, display=meta.get("display") or t, note=meta.get("note", ""), desc=meta.get("desc", ""),
               status=meta["status"], sector=meta.get("sector", ""),
               position=position_of(meta),
               state=state, state_he=STATE_HE[state], warning=warning,
               price=round(price, 2), close=round(close, 2),
               change_pct=round((price / prev - 1) * 100, 2) if prev else None,
               ma150=round(ma150, 2), dist150_pct=round(dist_pct, 1) if dist_pct is not None else None,
               dist150_atr=round(dist_atr, 2) if dist_atr is not None else None,
               atr=round(atr, 2), atr_pct=round(atr / price * 100, 1) if price else None,
               touch=touch, setup=None)
    if setup:
        g = grade(setup)
        row["setup"] = dict(type=setup["type"], entry_type=setup["entry_type"],
                            entry=round(setup["entry"], 2), stop=round(setup["stop"], 2),
                            tp1=round(setup["tp1"], 2), tp2=round(setup["tp2"], 2),
                            signals=setup["signals"], letter=g["letter"],
                            quality=g["quality"], rr=g["rr"], risk_pct=g["risk_pct"],
                            time_stop=setup.get("time_stop", C.TIME_STOP_DAYS))
    elif touch == "brewing":
        # תוכנית מתוכננת למתבשל: כניסה סביב הממוצע, סטופ מתחתיו, יעד 2R
        entry = round(ma150, 2)
        stop = round(ma150 - atr, 2)
        row["setup"] = dict(type="נגיעה בממוצע 150", entry_type="pullback", planned=True,
                            entry=entry, stop=stop,
                            tp1=round(entry + 2 * (entry - stop), 2),
                            tp2=round(entry + 3 * (entry - stop), 2),
                            signals=["מתבשל ליד ממוצע 150"], letter=None,
                            quality=None, rr=2.0, risk_pct=round((entry - stop) / entry * 100, 1),
                            time_stop=C.TIME_STOP_DAYS)
    return row

def format_row(row):
    """שורת סיכום אחת לטלגרם."""
    if row.get("error"):
        return f"{row.get('display', row['ticker'])}: {row['error']}"
    line = (f"{row.get('display', row['ticker'])} [{row['state_he']}] {row['price']} ({row['change_pct']:+.1f}%) "
            f"מרחק מממוצע 150: {row['dist150_pct']:+.1f}% / {row['dist150_atr']:+.1f} ATR, "
            f"ATR {row['atr_pct']}%")
    if row.get("note"):
        line += f" · {row['note']}"
    pos = row.get("position")
    if pos:
        bits = []
        if pos.get("shares") is not None:
            bits.append(f"{pos['shares']:g} מניות")
        if pos.get("entry_price") is not None:
            bits.append(f"כניסה {pos['entry_price']:g}")
        if pos.get("stop_price") is not None:
            bits.append(f"סטופ {pos['stop_price']:g}")
        if pos.get("tp1") is not None:
            bits.append(f"יעד 1 {pos['tp1']:g}")
        if pos.get("tp2") is not None:
            bits.append(f"יעד 2 {pos['tp2']:g}")
        if bits:
            line += "\n  פוזיציה: " + " · ".join(bits)
        if pos.get("plan_note"):
            line += f"\n  תוכנית: {pos['plan_note']}"
    s = row.get("setup")
    if s:
        line += (f"\n  {s['type']}: כניסה {s['entry']} סטופ {s['stop']} "
                 f"יעד 1 {s['tp1']} יעד 2 {s['tp2']}"
                 + (f" דרגה {s['letter']}" if s.get("letter") else " (מתוכנן)"))
    return line
