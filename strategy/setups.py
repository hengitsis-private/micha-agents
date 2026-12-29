"""סטאפ תיקון לפי שיטת מיכו: חזרה לממוצע 20, לאזור הזהב או לתמיכה, בתוך מגמה עולה."""
import numpy as np
import config as C
from strategy.indicators import confirmed_swings, trend_ok
from strategy.exits import build_plan

def pullback(d, i, sl, sh):
    if not trend_ok(d, i) or np.isnan(d.atr.iloc[i]):
        return None
    lows, highs = confirmed_swings(d, i, sl, sh)
    if len(lows) < 2 or len(highs) < 2 or not (lows[-1] > lows[-2] and highs[-1] > highs[-2]):
        return None
    r = d.iloc[i]; price = float(r.Close)
    win = d.iloc[max(0, i - C.FIB_LOOKBACK + 1):i + 1]
    hi, lo = win.High.max(), win.Low.min()
    fib50, fib618 = hi - 0.5 * (hi - lo), hi - 0.618 * (hi - lo)
    sups = [x for x in lows[-6:] if x < price]
    signals = [name for name, ok in (
        ("ממוצע 20",  abs(price - r.ma20) / r.ma20 < C.NEAR_MA20_PCT),
        ("אזור הזהב", fib618 <= price <= fib50),
        ("תמיכה",     bool(sups) and (price - max(sups)) / price < C.NEAR_SUPPORT_PCT),
    ) if ok]
    if not signals:
        return None
    res = [x for x in highs[-6:] if x > price]
    return build_plan(d, i, kind="תיקון", entry_type="pullback", entry=price,
                      base_low=float(lows[-1]) * C.STRUCT_STOP_BUFFER,
                      tp1=float(min(res)) if res else None,
                      tp2_hint=float(highs[-1]), signals=signals)

def ma150_touch_state(d, i):
    """מצב סטאפ נגיעה בממוצע 150: 'trigger', 'brewing' או None.
    מגמה: סגירה מעל ממוצע 150 עולה (שיפוע 20 יום חיובי) וממוצע 50 מעל 150.
    מתבשל: המחיר ירד מלפחות 5% מעל הממוצע (ב-10 הימים האחרונים) לתוך ATR אחד ממנו.
    טריגר: השפל נגע בממוצע (בתוך 1%), הסגירה מעליו ומעל השיא של אתמול."""
    if i < 1:
        return None
    r = d.iloc[i]
    if any(np.isnan(x) for x in (r.ma50, r.ma150, r.ma150_slope20, r.atr)) or r.atr <= 0:
        return None
    if not (r.Close > r.ma150 and r.ma150_slope20 > 0 and r.ma50 > r.ma150):
        return None
    win = d.iloc[max(0, i - 9):i + 1]
    was_above = bool(((win.Close / win.ma150 - 1) >= C.MA150_TOUCH_WAS_ABOVE_PCT).any())
    dist_atr = (r.Close - r.ma150) / r.atr
    if not was_above or not (0 <= dist_atr <= C.MA150_TOUCH_MAX_DIST_ATR):
        return None
    touched = r.Low <= r.ma150 * (1 + C.MA150_TOUCH_LOW_TOL)
    if touched and r.Close > d.High.iloc[i - 1]:
        return "trigger"
    return "brewing"

def ma150_touch(d, i, sl, sh):
    """סטאפ נגיעה בממוצע 150 כשהטריגר התממש. סטופ מתחת לשפל הנגיעה או ממוצע פחות ATR."""
    if ma150_touch_state(d, i) != "trigger":
        return None
    r = d.iloc[i]; price = float(r.Close)
    lows, highs = confirmed_swings(d, i, sl, sh)
    res = [x for x in highs[-6:] if x > price]
    signals = ["נגיעה בממוצע 150"]
    if r.vol20 and r.Volume / r.vol20 >= 1.2:
        signals.append("חיזוק ווליום")
    if not np.isnan(r.rsi) and i >= 1 and d.rsi.iloc[i - 1] < 50 <= r.rsi:
        signals.append("RSI חוצה 50")
    return build_plan(d, i, kind="נגיעה בממוצע 150", entry_type="pullback", entry=price,
                      base_low=min(float(r.Low) * C.STRUCT_STOP_BUFFER, float(r.ma150 - r.atr)),
                      tp1=float(min(res)) if res else None,
                      tp2_hint=float(highs[-1]) if len(highs) else None, signals=signals)
