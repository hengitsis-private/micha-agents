"""ציון ו-Backtest: לכל מניה ברשימה מזהה את הסטאפ הנוכחי הטוב ביותר ונותן דרגה.
ה-backtest המלא (5 שנים על מדגם מהמדד) רץ פעם בשבוע ונשמר במטמון; בשאר הימים
משתמשים במטמון. הפסיקה ייעוצית: סטאפ A/B נשמר ומוצג עם הפסיקה לידו, דרגה C
מופיעה בסיכום היומי. הרשימה האישית מוערכת תמיד, בלי שערי גילוי היקום."""
import random, time
from datetime import datetime, timezone
import config as C
from core.log import Logger, RUN_ID
from core.db import RunLock, tx, dumps
from core.notify import telegram
from core import data
from strategy.indicators import prepare
from strategy.grading import grade
from strategy import backtest, watchlist

log = Logger("grade")
OPEN = ("in_position", "tp1")

def load_watchlist():
    with tx() as cur:
        cur.execute("SELECT ticker FROM watchlist")
        return [r[0] for r in cur.fetchall()]

def compare_plans(pool):
    """משווה את תוכניות היציאה לכל סוג סטאפ, מול כניסה ביום אקראי באותן מניות."""
    lines = ["השוואת תוכניות יציאה (ממוצע R לעסקה, בסוגריים טווח הטעות)"]
    winners = []
    for kind in sorted({k[1] for k in pool}):
        lines += ["", kind]
        for plan, p in C.EXIT_PLANS.items():
            if kind == "תיקון" and plan != "half":
                continue                          # בתיקון היעדים לא תלויים בגובה תבנית
            r = backtest.compare(pool, plan, kind)
            log.info("plan result", type=kind, plan=plan, **r)
            label = p["label"] if kind != "תיקון" else "הקיימת"
            if "avg_r" not in r:
                lines.append(f"• {label}: רק {r['n']} עסקאות, אין מספיק מידע"); continue
            if r["passed"]:
                winners.append(f"{kind}, {label}")
            lines.append(f"• {label}: {r['avg_r']}R (±{r['err']}), אקראי {r['random_r']}R, "
                         f"חצי ראשון {r['first_half']} שני {r['second_half']}, {r['n']} עסקאות"
                         + (" ✓" if r["passed"] else ""))
    lines += ["", "עברו: " + "; ".join(winners) if winners else "אף תוכנית לא הייתה טובה בבירור מכניסה אקראית."]
    return "\n".join(lines)

def build_pool(market):
    """עסקאות העבר של כל סוגי הסטאפים, על מדגם קבוע מכל המדד.
    לא על הרשימה של הסורק: היא נבחרה כי המניות בה עלו, והתוצאה הייתה יוצאת טובה מדי."""
    names = data.sp500_nasdaq100()
    names = random.Random(C.BT_POOL_SEED).sample(names, min(C.BT_POOL_SIZE, len(names)))
    plans = list(C.EXIT_PLANS) if C.COMPARE_PLANS else None
    parts = []
    for i in range(0, len(names), C.SCAN_BATCH):
        for t, df in data.daily_many(names[i:i + C.SCAN_BATCH], C.BT_YEARS).items():
            try:
                if len(df) >= 400:
                    parts.append(backtest.collect(*prepare(df), market, plans, C.CONTROLS if C.COMPARE_PLANS else 0))
            except Exception:
                log.error("pool ticker failed", ticker=t)
    pool = backtest.merge(parts)
    log.info("pool ready", tickers=len(parts))
    return pool

def candidate_action(letter, verdict):
    """מה עושים עם סטאפ: 'save' נשמר ומוצג, 'summary' רק בסיכום היומי."""
    if letter == "C":
        return "summary" if C.GRADE_C_IN_SUMMARY else "drop"
    if C.BACKTEST_ADVISORY:
        return "save"                      # הפסיקה מוצגת ליד הסטאפ, לא מסתירה אותו
    return "save" if verdict == "מאושר" else "drop"

def is_backtest_day(now=None):
    return (now or datetime.now(timezone.utc)).weekday() == C.BT_WEEKDAY

def load_bt_cache():
    with tx() as cur:
        cur.execute("SELECT data, updated_at FROM bt_cache WHERE id = 1")
        row = cur.fetchone()
    if not row:
        return None, None
    age_days = (datetime.now(timezone.utc) - row[1]).days
    return row[0], age_days

def save_bt_cache(stats):
    with tx() as cur:
        cur.execute("""INSERT INTO bt_cache (id, data, updated_at) VALUES (1, %s, now())
                       ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data, updated_at = now()""",
                    (dumps(stats),))

def evaluate(t, judge_fn, market):
    """מחזיר (שורה או None, סטטוס לסטטיסטיקה). judge_fn(own, kind) -> פסיקת backtest."""
    df = data.daily(t, C.BT_YEARS)
    if len(df) < 400:
        return None, "no_data"
    d, sl, sh = prepare(df)
    s = backtest.best_setup(d, sl, sh)
    if not s:
        return None, "no_setup"
    g = grade(s)
    bt = judge_fn(backtest.collect(d, sl, sh, market), s["type"])
    g["quality"] = max(0, min(100, g["quality"] + bt["bonus"]))
    row = dict(ticker=t, **{k: v for k, v in s.items() if k != "i"}, **g, backtest=bt,
               setup_date=str(d.index[-1].date()))
    log.info("graded", ticker=t, type=s["type"], letter=g["letter"], verdict=bt["verdict"],
             n=bt["n"], avg_r=bt["avg_r"], method=bt["method"],
             own_n=bt["own"]["n"], own_avg_r=bt["own"]["avg_r"])
    action = candidate_action(g["letter"], bt["verdict"])
    if action == "save":
        return row, "approved" if bt["verdict"] == "מאושר" else "advisory"
    if action == "summary":
        return row, "graded_c"
    return None, "rejected" if bt["verdict"] == "נדחה" else "not_enough_info"

def evaluate_personal():
    """מצב הרשימה האישית, בלי שערי גילוי. נשמר ב-DB לדוחות ולדשבורד."""
    metas = watchlist.personal()
    frames = data.daily_many([m["ticker"] for m in metas], C.SCAN_PERIOD)
    rows = []
    for meta in metas:
        try:
            rows.append(watchlist.analyze(meta, frames.get(meta["ticker"])))
        except Exception:
            log.error("personal ticker failed", ticker=meta["ticker"])
    with tx() as cur:
        cur.execute("DELETE FROM personal_watchlist")
        for r in rows:
            cur.execute("INSERT INTO personal_watchlist (ticker, data, run_id) VALUES (%s, %s, %s)",
                        (r["ticker"], dumps(r), RUN_ID))
    return rows

def save_candidates(rows):
    """פוזיציות פתוחות נשמרות עם התוכנית המקורית. כל השאר מתחלף ומתאפס."""
    with tx() as cur:
        cur.execute("SELECT ticker FROM monitor_state WHERE state->>'status' IN %s", (OPEN,))
        keep = [r[0] for r in cur.fetchall()]
        cur.execute("DELETE FROM trade_candidates WHERE NOT (ticker = ANY(%s))", (keep,))
        cur.execute("DELETE FROM monitor_state WHERE NOT (ticker = ANY(%s))", (keep,))
        for r in rows:
            if r["ticker"] in keep:
                continue
            cur.execute("INSERT INTO trade_candidates (ticker, data, run_id) VALUES (%s, %s, %s)",
                        (r["ticker"], dumps(r), RUN_ID))
    log.info("candidates saved", added=len([r for r in rows if r["ticker"] not in keep]), open_kept=len(keep))

def format_candidate(r):
    p, bt = (lambda x: round(x, 2)), r["backtest"]
    cmp, own = bt["compare"], bt.get("own") or {}
    mine = f"{own['n']} מקרים, ממוצע {own['avg_r']}R" if own.get("n") else "אין מקרים"
    return (f"{r['ticker']} | {r['type']} | דרגה {r['letter']} | איכות {r['quality']} | סיכון {r['risk']}\n"
            f"כניסה {p(r['entry'])}{' (בפריצה)' if r['entry_type'] == 'breakout' else ''}"
            f"  סטופ {p(r['stop'])} (-{r['risk_pct']}%)\n"
            f"יעד 1 {p(r['tp1'])} (+{r['gain1_pct']}%)  יעד 2 {p(r['tp2'])} (+{r['gain2_pct']}%)  R:R {r['rr']}\n"
            f"אותות: {', '.join(r['signals'])}\n"
            f"Backtest (ייעוצי): {bt['verdict']} | {bt['n']} מקרים, הצלחה {bt['win_rate']}, ממוצע {bt['avg_r']}R | "
            f"סטופ {bt['method']} (קלאסי {cmp['classic']['avg_r']}R, Bulkowski {cmp['bulkowski']['avg_r']}R)\n"
            f"במניה עצמה: {mine}")

def main():
    start, approved, grade_c, stats = time.time(), [], [], {}
    with RunLock(C.LOCKS["grade"], log):
        try:
            market = backtest.market_up(data.daily("SPY", C.BT_YEARS))
            cached, age = load_bt_cache()
            if is_backtest_day() or cached is None or age > C.BT_CACHE_MAX_DAYS:
                pool = build_pool(market)
                stats_by_kind = backtest.pool_stats(pool, C.MARKET_FILTER)
                save_bt_cache(stats_by_kind)
                if C.COMPARE_PLANS:
                    telegram(compare_plans(pool), log)   # שבועי בלבד, ביום ה-backtest
                log.info("backtest refreshed", cache_age_days=age)
            else:
                stats_by_kind = cached
                log.info("backtest from cache", cache_age_days=age)
        except Exception:
            log.error("pool failed")
            telegram(f"הציון נכשל: אין נתונים ל-backtest. run_id: {RUN_ID}", log); return
        judge_fn = lambda own, kind: backtest.judge_cached(stats_by_kind, own, kind)
        market_ok = bool(market.iloc[-1]) or not C.MARKET_FILTER
        log.info("market", above_200=bool(market.iloc[-1]), filter_on=C.MARKET_FILTER)
        tickers = load_watchlist() if market_ok else []
        personal_tickers = [m["ticker"] for m in watchlist.personal()]
        for t in sorted(set(tickers) | set(personal_tickers)):
            try:
                row, status = evaluate(t, judge_fn, market)
                if row and status == "graded_c":
                    grade_c.append(row)
                elif row:
                    approved.append(row)
            except Exception:
                status = "failed"; log.error("ticker failed", ticker=t)
            stats[status] = stats.get(status, 0) + 1
            time.sleep(0.5)
        approved.sort(key=lambda r: (r["letter"], -r["quality"]))
        save_candidates(approved)
        personal_rows = evaluate_personal()
    log.info("grading finished", saved=len(approved), grade_c=len(grade_c),
             seconds=round(time.time() - start, 1), stats=stats)
    parts = ["\n\n".join(map(format_candidate, approved)) if approved
             else "אין היום סטאפים בדרגה A/B."]
    if grade_c:
        parts.append("דרגה C (סיכום בלבד):\n" + "\n".join(
            f"{r['ticker']} | {r['type']} | איכות {r['quality']} | כניסה {round(r['entry'], 2)} "
            f"סטופ {round(r['stop'], 2)} יעד 1 {round(r['tp1'], 2)} | backtest: {r['backtest']['verdict']}"
            for r in grade_c))
    if personal_rows:
        parts.append("רשימה אישית:\n" + "\n".join(watchlist.format_row(r) for r in personal_rows))
    telegram("\n\n".join(parts), log)

if __name__ == "__main__":
    main()
