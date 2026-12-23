"""Backtest: מאתר כל הופעה היסטורית של סטאפ באותה מניה ומדמה את תוכנית היציאה,
בשתי שיטות הסטופ, בנפרד לכל סוג סטאפ."""
import numpy as np
import config as C
from strategy.setups import pullback
from strategy.patterns import pattern_setups
from strategy.grading import grade
from strategy.exits import simulate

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

def run(d, sl, sh, setup_type):
    """מחזיר את הסטטיסטיקה לסוג הסטאפ המבוקש, את השיטה הטובה יותר ואת הפסיקה."""
    res = {m: [] for m in METHODS}
    i, until = 200, len(d) - 1 - C.MAX_HOLD_DAYS
    while i < until:
        hits = [s for s in all_setups(d, i, sl, sh)
                if s["type"] == setup_type and grade(s)["letter"] in ("A", "B")]
        if hits:
            for m in METHODS:
                r = simulate(d, hits[0], m)
                if r is not None: res[m].append(r)
            i += C.TIME_STOP_DAYS                 # בלי עסקאות חופפות
        else:
            i += 1
    by = {m: _stats(rs) for m, rs in res.items()}
    best = max(METHODS, key=lambda m: by[m]["avg_r"] if by[m]["avg_r"] is not None else -99)
    b = by[best]
    if b["n"] < C.BT_MIN_SAMPLES: verdict = "אין מספיק מידע"
    elif b["avg_r"] > C.BT_MIN_AVG_R and b["win_rate"] >= C.BT_MIN_WIN_RATE: verdict = "מאושר"
    else: verdict = "נדחה"
    return dict(**b, method=best, compare=by, verdict=verdict, setup_type=setup_type)
