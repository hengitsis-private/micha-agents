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
