"""Backtest: כל סוג סטאפ נבדק על מדגם רחב של מניות יחד, כדי שיהיו מספיק מקרים.
הפסיקה לפי המדגם. העבר של המניה עצמה רק מוסיף או מוריד מעט מהציון."""
import numpy as np
import config as C
from strategy.setups import pullback
from strategy.patterns import pattern_setups
from strategy.grading import grade
from strategy.exits import simulate
from strategy import trend_template

METHODS = ("classic", "bulkowski")

def all_setups(d, i, sl, sh):
    out = pattern_setups(d, i)
    s = pullback(d, i, sl, sh)
    if s: out.append(s)
    return out

def best_setup(d, sl, sh):
    """הסטאפ הנוכחי (ביום האחרון) עם ציון האיכות הגבוה ביותר."""
    setups = all_setups(d, len(d) - 1, sl, sh)
    return max(setups, key=lambda s: grade(s)["quality"]) if setups else None

def _stats(rs):
    if not rs: return dict(n=0, win_rate=None, avg_r=None)
    return dict(n=len(rs), win_rate=round(sum(r > 0 for r in rs) / len(rs), 2),
                avg_r=round(float(np.mean(rs)), 2))

def market_up(index_df):
    """לכל יום: האם מדד השוק (SPY) סגר מעל ממוצע 200 שלו."""
    c = index_df["Close"]
    return c > c.rolling(200).mean()

def collect(d, sl, sh, market):
    """כל העסקאות שהיו במניה אחת: {(סוג סטאפ, שיטה): [(תוצאה ב-R, האם השוק היה מעל ממוצע 200)]}. בלי עסקאות חופפות מאותו סוג."""
    out, busy = {}, {}
    tt = trend_template.passes(d).values
    up = market.reindex(d.index).ffill().eq(True).values
    for i in range(252, len(d) - 1 - C.MAX_HOLD_DAYS):
        if not tt[i]:
            continue
        for s in all_setups(d, i, sl, sh):
            kind = s["type"]
            if i < busy.get(kind, 0) or grade(s)["letter"] not in ("A", "B"):
                continue
            busy[kind] = i + C.TIME_STOP_DAYS
            for m in METHODS:
                r = simulate(d, s, m)
                if r is not None:
                    out.setdefault((kind, m), []).append((r, bool(up[i])))
    return out

def merge(parts):
    out = {}
    for p in parts:
        for k, rs in p.items():
            out.setdefault(k, []).extend(rs)
    return out

def _pick(trades, only_up):
    return [r for r, up in trades if up or not only_up]

def judge(pool, own, kind, only_up=False):
    """פסיקה לסוג סטאפ לפי המדגם המשותף, עם הסטטיסטיקה של המניה עצמה לידה."""
    by = {m: _stats(_pick(pool.get((kind, m), []), only_up)) for m in METHODS}
    best = max(METHODS, key=lambda m: by[m]["avg_r"] if by[m]["avg_r"] is not None else -99)
    b, mine = by[best], _stats(_pick(own.get((kind, best), []), only_up))
    if b["n"] < C.BT_MIN_POOL: verdict = "אין מספיק מידע"
    elif b["avg_r"] > C.BT_MIN_AVG_R and b["win_rate"] >= C.BT_MIN_WIN_RATE: verdict = "מאושר"
    else: verdict = "נדחה"
    bonus = 0
    if mine["n"] >= C.BT_MIN_SAMPLES:
        bonus = C.BT_OWN_BONUS if mine["avg_r"] > 0 else -C.BT_OWN_BONUS
    return dict(**b, method=best, compare=by, verdict=verdict, setup_type=kind, own=mine, bonus=bonus)
