"""ציון ו-Backtest: לכל מניה ברשימה מזהה את הסטאפ הנוכחי הטוב ביותר, נותן דרגה,
ובודק את סוג הסטאפ ב-backtest של 5 שנים על מדגם מניות מהמדד. המאושרים נשמרים ב-trade_candidates."""
import random, time
import config as C
from core.log import Logger, RUN_ID
from core.db import RunLock, tx, dumps
from core.notify import telegram
from core import data
from strategy.indicators import prepare
from strategy.grading import grade
from strategy import backtest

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

def evaluate(t, pool, market):
    """מחזיר (שורה או None, סטטוס לסטטיסטיקה)."""
    df = data.daily(t, C.BT_YEARS)
    if len(df) < 400:
        return None, "no_data"
    d, sl, sh = prepare(df)
    s = backtest.best_setup(d, sl, sh)
    if not s:
        return None, "no_setup"
    g = grade(s)
    if g["letter"] == "C":
        log.info("graded C", ticker=t, **g)
        return None, "graded_c"
    bt = backtest.judge(pool, backtest.collect(d, sl, sh, market), s["type"], C.MARKET_FILTER)
    g["quality"] = max(0, min(100, g["quality"] + bt["bonus"]))
    row = dict(ticker=t, **{k: v for k, v in s.items() if k != "i"}, **g, backtest=bt,
               setup_date=str(d.index[-1].date()))
    log.info("graded", ticker=t, type=s["type"], letter=g["letter"], verdict=bt["verdict"],
             n=bt["n"], avg_r=bt["avg_r"], method=bt["method"],
             own_n=bt["own"]["n"], own_avg_r=bt["own"]["avg_r"])
    if bt["verdict"] == "מאושר":
        return row, "approved"
    return None, "rejected" if bt["verdict"] == "נדחה" else "not_enough_info"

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
            f"Backtest על המדגם: {bt['n']} מקרים, הצלחה {bt['win_rate']}, ממוצע {bt['avg_r']}R | "
            f"סטופ {bt['method']} (קלאסי {cmp['classic']['avg_r']}R, Bulkowski {cmp['bulkowski']['avg_r']}R)\n"
            f"במניה עצמה: {mine}")

def main():
    start, approved, stats = time.time(), [], {}
    with RunLock(C.LOCKS["grade"], log):
        try:
            market = backtest.market_up(data.daily("SPY", C.BT_YEARS))
            pool = build_pool(market)
        except Exception:
            log.error("pool failed")
            telegram(f"הציון נכשל: אין נתונים ל-backtest. run_id: {RUN_ID}", log); return
        if C.COMPARE_PLANS:
            telegram(compare_plans(pool), log)
        market_ok = bool(market.iloc[-1]) or not C.MARKET_FILTER
        log.info("market", above_200=bool(market.iloc[-1]), filter_on=C.MARKET_FILTER)
        for t in load_watchlist() if market_ok else []:
            try:
                row, status = evaluate(t, pool, market)
                if row: approved.append(row)
            except Exception:
                status = "failed"; log.error("ticker failed", ticker=t)
            stats[status] = stats.get(status, 0) + 1
            time.sleep(0.5)
        approved.sort(key=lambda r: (r["letter"], -r["quality"]))
        save_candidates(approved)
    log.info("grading finished", saved=len(approved), seconds=round(time.time() - start, 1), stats=stats)
    telegram("\n\n".join(map(format_candidate, approved)) if approved
             else f"אין היום סטאפים מאושרים. run_id: {RUN_ID}", log)

if __name__ == "__main__":
    main()
