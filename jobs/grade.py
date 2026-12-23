"""ציון ו-Backtest: לכל מניה ברשימה מזהה את הסטאפ הנוכחי הטוב ביותר, נותן דרגה,
ומריץ backtest של 5 שנים. המאושרים נשמרים ב-trade_candidates."""
import time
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

def evaluate(t):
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
    bt = backtest.run(d, sl, sh, s["type"])
    row = dict(ticker=t, **{k: v for k, v in s.items() if k != "i"}, **g, backtest=bt,
               setup_date=str(d.index[-1].date()))
    log.info("graded", ticker=t, type=s["type"], letter=g["letter"], verdict=bt["verdict"],
             n=bt["n"], avg_r=bt["avg_r"], method=bt["method"])
    return (row, "approved") if bt["verdict"] == "מאושר" else (None, "rejected")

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
    cmp = bt["compare"]
    return (f"{r['ticker']} | {r['type']} | דרגה {r['letter']} | איכות {r['quality']} | סיכון {r['risk']}\n"
            f"כניסה {p(r['entry'])}{' (בפריצה)' if r['entry_type'] == 'breakout' else ''}"
            f"  סטופ {p(r['stop'])} (-{r['risk_pct']}%)\n"
            f"יעד 1 {p(r['tp1'])} (+{r['gain1_pct']}%)  יעד 2 {p(r['tp2'])} (+{r['gain2_pct']}%)  R:R {r['rr']}\n"
            f"אותות: {', '.join(r['signals'])}\n"
            f"Backtest: {bt['n']} מקרים, הצלחה {bt['win_rate']}, ממוצע {bt['avg_r']}R | "
            f"סטופ {bt['method']} (קלאסי {cmp['classic']['avg_r']}R, Bulkowski {cmp['bulkowski']['avg_r']}R)")

def main():
    start, approved, stats = time.time(), [], {}
    with RunLock(C.LOCKS["grade"], log):
        for t in load_watchlist():
            try:
                row, status = evaluate(t)
                if row: approved.append(row)
            except Exception:
                status = "failed"; log.error("ticker failed", ticker=t)
            stats[status] = stats.get(status, 0) + 1
            time.sleep(0.5)
        approved.sort(key=lambda r: (r["letter"], -(r["backtest"]["avg_r"] or 0)))
        save_candidates(approved)
    log.info("grading finished", saved=len(approved), seconds=round(time.time() - start, 1), stats=stats)
    telegram("\n\n".join(map(format_candidate, approved)) if approved
             else f"אין היום סטאפים מאושרים. run_id: {RUN_ID}", log)

if __name__ == "__main__":
    main()
