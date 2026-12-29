"""Backtest: כל סוג סטאפ נבדק על מדגם רחב של מניות יחד, כדי שיהיו מספיק מקרים.
הפסיקה לפי המדגם. העבר של המניה עצמה רק מוסיף או מוריד מעט מהציון."""
import numpy as np
import config as C
from strategy.setups import pullback, ma150_touch
from strategy.patterns import pattern_setups
from strategy.grading import grade
from strategy.exits import simulate, with_plan
from strategy import trend_template

METHODS = ("classic", "bulkowski")

def all_setups(d, i, sl, sh):
    out = pattern_setups(d, i)
    s = pullback(d, i, sl, sh)
    if s: out.append(s)
    s = ma150_touch(d, i, sl, sh)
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

def _control(d, s, days, rng):
    """אותה עסקה בדיוק (סטופ ויעדים באותם אחוזים), אבל בכניסה ביום אקראי במגמה תקינה."""
    i = int(rng.choice(days)); k = float(d.Close.iloc[i]) / s["entry"]
    return simulate(d, {**s, "i": i, "entry_type": "pullback", "entry": s["entry"] * k,
                        "stop": s["stop"] * k, "tp1": s["tp1"] * k, "tp2": s["tp2"] * k}, "classic")

def collect(d, sl, sh, market, plans=None, controls=0):
    """כל העסקאות שהיו במניה אחת, בלי עסקאות חופפות מאותו סוג:
    {(תוכנית יציאה, סוג סטאפ, שיטה): [(תוצאה ב-R, האם השוק מעל ממוצע 200, האם בחצי השני של התקופה)]}."""
    plans, out, busy = plans or [C.EXIT_PLAN], {}, {}
    tt = trend_template.passes(d).values
    up = market.reindex(d.index).ffill().eq(True).values
    middle = market.index[(252 + len(market)) // 2]
    late = d.index >= middle
    days = [i for i in range(252, len(d) - 1 - C.MAX_HOLD_DAYS) if tt[i]]
    rng = np.random.default_rng(C.BT_POOL_SEED)
    for i in days:
        for base in all_setups(d, i, sl, sh):
            for plan in plans:
                s, key = with_plan(base, plan), (plan, base["type"])
                if i < busy.get(key, 0) or grade(s)["letter"] not in ("A", "B"):
                    continue
                busy[key] = i + s["time_stop"]
                for m in METHODS:
                    r = simulate(d, s, m)
                    if r is not None:
                        out.setdefault((*key, m), []).append((r, bool(up[i]), bool(late[i])))
                if r is not None:
                    for _ in range(controls):
                        out.setdefault((*key, "control"), []).append((_control(d, s, days, rng), True, False))
    return out

def compare(pool, plan, kind):
    """תוכנית יציאה אחת לסוג סטאפ אחד: ממוצע, טווח טעות, מול כניסה אקראית, ובכל חצי תקופה."""
    t = pool.get((plan, kind, "classic"), [])
    c = [r for r, _, _ in pool.get((plan, kind, "control"), []) if r is not None]
    if len(t) < C.BT_MIN_POOL or len(c) < C.BT_MIN_POOL:
        return dict(n=len(t), passed=False)
    rs = [r for r, _, _ in t]
    first, second = [r for r, _, l in t if not l], [r for r, _, l in t if l]
    err = 1.96 * np.std(rs) / len(rs) ** 0.5
    # סף של 3 סטיות תקן ולא 2: בודקים הרבה צירופים, ואחד מהם יכול להיראות טוב במקרה
    edge_err = 3 * (np.var(rs) / len(rs) + np.var(c) / len(c)) ** 0.5
    avg, rnd = float(np.mean(rs)), float(np.mean(c))
    h1, h2 = (float(np.mean(x)) if x else 0.0 for x in (first, second))
    return dict(n=len(rs), avg_r=round(avg, 2), err=round(float(err), 2), random_r=round(rnd, 2),
                first_half=round(h1, 2), second_half=round(h2, 2), win_rate=round(sum(r > 0 for r in rs) / len(rs), 2),
                passed=bool(avg - err > 0 and avg - rnd > edge_err and h1 > 0 and h2 > 0))

def merge(parts):
    out = {}
    for p in parts:
        for k, rs in p.items():
            out.setdefault(k, []).extend(rs)
    return out

def _pick(trades, only_up):
    return [r for r, up, _ in trades if up or not only_up]

SETUP_KINDS = ("תיקון", "דגל", "ספל וידית", "בסיס שטוח", "נגיעה בממוצע 150")

def pool_stats(pool, only_up=False):
    """סטטיסטיקת מדגם לכל סוג סטאפ ושיטה, לשמירה במטמון השבועי."""
    return {kind: {m: _stats(_pick(pool.get((C.EXIT_PLAN, kind, m), []), only_up)) for m in METHODS}
            for kind in SETUP_KINDS}

def _verdict(by, own, kind):
    best = max(METHODS, key=lambda m: by[m]["avg_r"] if by[m]["avg_r"] is not None else -99)
    b, mine = by[best], _stats(_pick(own.get((C.EXIT_PLAN, kind, best), []), False))
    if b["n"] < C.BT_MIN_POOL: verdict = "אין מספיק מידע"
    elif b["avg_r"] > C.BT_MIN_AVG_R and b["win_rate"] >= C.BT_MIN_WIN_RATE: verdict = "מאושר"
    else: verdict = "נדחה"
    bonus = 0
    if mine["n"] >= C.BT_MIN_SAMPLES:
        bonus = C.BT_OWN_BONUS if mine["avg_r"] > 0 else -C.BT_OWN_BONUS
    return dict(**b, method=best, compare=by, verdict=verdict, setup_type=kind, own=mine, bonus=bonus)

def judge(pool, own, kind, only_up=False):
    """פסיקה לסוג סטאפ לפי המדגם המשותף, עם הסטטיסטיקה של המניה עצמה לידה."""
    by = {m: _stats(_pick(pool.get((C.EXIT_PLAN, kind, m), []), only_up)) for m in METHODS}
    own = {(C.EXIT_PLAN, kind, m): [(r, True, l) for r, up, l in own.get((C.EXIT_PLAN, kind, m), [])
                                     if up or not only_up] for m in METHODS}
    return _verdict(by, own, kind)

def judge_cached(stats, own, kind):
    """אותה פסיקה, אבל סטטיסטיקת המדגם מגיעה מהמטמון השבועי במקום חישוב יומי מלא."""
    empty = dict(n=0, win_rate=None, avg_r=None)
    by = {m: (stats.get(kind) or {}).get(m) or empty for m in METHODS}
    return _verdict(by, own, kind)
