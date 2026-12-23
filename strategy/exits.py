"""תוכנית יציאה: סטופ, שני יעדים, סטופ נגרר ועצירת זמן.
אותו קוד משמש גם את ה-backtest וגם את המעקב, כך שההתנהגות זהה."""
import numpy as np
import config as C
from strategy.indicators import vol_stop

def with_plan(s, name):
    """מחזיר עותק של הסטאפ עם היעדים ועצירת הזמן של תוכנית יציאה. בסטאפ תיקון אין גובה, ולכן אין שינוי."""
    if not s.get("height"):
        return s
    p, e, risk = C.EXIT_PLANS[name], s["entry"], s["entry"] - s["stop"]
    tp1 = e + p["tp1"] * s["height"]
    tp2 = max(e + p["tp2"] * s["height"], tp1 + 0.5 * risk)
    return {**s, "tp1": float(tp1), "tp2": float(tp2), "time_stop": p["days"], "rr_on": p["rr_on"], "plan": name}

def build_plan(d, i, kind, entry_type, entry, base_low, signals,
               tp1=None, tp2_hint=None, height=None):
    """בונה סטאפ מלא. סטופ = הקרוב למחיר מבין הסטופ המבני וסטופ התנודתיות.
    אם גם הוא רחוק מ-MAX_RISK_PCT, אין סטאפ."""
    vs = vol_stop(d, i)
    atr = d.atr.iloc[i]
    room = C.MIN_STOP_ATR * atr if not np.isnan(atr) else 0.0   # סטופ צמוד מדי נפגע מרעש רגיל
    stops = [x for x in (base_low, vs) if x is not None and entry - x > room]
    if not stops:
        return None
    stop = max(stops)
    risk = entry - stop
    if risk / entry * 100 > C.MAX_RISK_PCT:
        return None
    # תיקון: התנגדות קרובה ושיא קודם. בתבנית היעדים נקבעים מיד אחר כך, ב-with_plan
    tp1 = tp1 if tp1 and tp1 > entry else entry + C.MIN_RR_TARGET * risk
    tp2 = max(tp2_hint or 0, entry + C.MIN_RR_TARGET * risk)
    tp2 = max(tp2, tp1 + 0.5 * risk)
    r = d.iloc[i]
    s = dict(i=i, type=kind, entry_type=entry_type, entry=float(entry),
                stop=float(stop), structural_stop=float(base_low), vol_stop=vs,
                tp1=float(tp1), tp2=float(tp2), signals=signals,
                atr=float(r.atr), ma150=float(r.ma150),
                vol_ratio=float(r.Volume / r.vol20) if r.vol20 else 1.0,
                height=float(height) if height else None, time_stop=C.TIME_STOP_DAYS, rr_on="tp1", plan=None)
    return with_plan(s, C.EXIT_PLAN)

def trailing_stop(d, j, current):
    """גרירה לפי Bulkowski: אף פעם לא יורד."""
    vs = vol_stop(d, j)
    return max(current, vs) if vs is not None else current

def simulate(d, s, method="bulkowski"):
    """מדמה את העסקה מיום הסטאפ. מחזיר תוצאה ביחידות סיכון (R), או None אם לא הייתה כניסה.
    שתי השיטות מתחילות מאותו סטופ, זה שנשלח בהתראה. ההבדל הוא בניהול אחרי יעד 1.
    classic: אחרי יעד 1 לכניסה, יציאה בסגירה מתחת לממוצע 20.
    bulkowski: אחרי יעד 1 נגרר בכל שיא חדש."""
    e, start = s["entry"], s["i"]
    if s["entry_type"] == "breakout":            # תבנית: מחכים לפריצה
        last = min(start + 1 + C.BREAKOUT_TRIGGER_DAYS, len(d))
        start = next((j for j in range(start + 1, last) if d.High.iloc[j] >= e), None)
        if start is None:
            return None
        e = max(e, float(d.Open.iloc[start]))     # נפתחה בפער מעל הקו: נכנסים במחיר הפתיחה
        if e >= s["tp1"]:
            return None                           # ברחה לפני שאפשר היה להיכנס
    stop0 = s["stop"]
    risk = e - stop0
    if risk <= 0:
        return None
    if s["entry_type"] == "breakout" and d.Low.iloc[start] <= stop0:
        return -1.0                               # סטופ כבר ביום הפריצה (הנחה שמרנית)
    stop, half, pnl, peak = stop0, False, 0.0, e
    end = min(start + 1 + C.MAX_HOLD_DAYS, len(d))
    for k, j in enumerate(range(start + 1, end), 1):
        r = d.iloc[j]; size = 0.5 if half else 1.0
        if r.Low <= stop:                         # סטופ קודם (הנחה שמרנית)
            return (pnl + size * (min(stop, r.Open) - e)) / risk   # פער למטה: יוצאים בפתיחה
        if not half and r.High >= s["tp1"]:
            pnl += 0.5 * (s["tp1"] - e); half = True; stop = max(stop, e)
        if half and r.High >= s["tp2"]:
            return (pnl + 0.5 * (s["tp2"] - e)) / risk
        if half and method == "bulkowski" and r.High > peak:
            stop = trailing_stop(d, j, stop)
        peak = max(peak, r.High)
        if (half and method == "classic" and r.Close < r.ma20) or (not half and k >= s.get("time_stop", C.TIME_STOP_DAYS)):
            return (pnl + (0.5 if half else 1.0) * (r.Close - e)) / risk
    return (pnl + (0.5 if half else 1.0) * (d.Close.iloc[end - 1] - e)) / risk
