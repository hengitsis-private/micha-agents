"""דוח מסחר וירטואלי: אחרי הסגירה שולח רווח והפסד של כל העסקאות."""
import config as C
from core.log import Logger
from core.db import RunLock, tx
from core.notify import telegram
from core import data
from strategy.paper import pnl, money

log = Logger("report")
RESULT = {"tp2": "יעד 2", "stop": "סטופ", "trail_stop": "סטופ נגרר", "time_stop": "עצירת זמן"}

def build(trades, last_price):
    """trades: {מזהה: עסקה}. last_price: פונקציה שמחזירה מחיר אחרון לטיקר."""
    open_, closed = [], []
    for tid, p in trades.items():
        (open_ if p["status"] == "open" else closed).append((tid.rsplit("|", 1)[0], p))
    lines, total, invested = [f"דוח מסחר וירטואלי (${C.PAPER_USD:g} לעסקה)"], 0.0, 0.0
    if open_:
        lines.append("\nפתוחות:")
    for t, p in sorted(open_, key=lambda x: x[1]["opened"]):
        try:
            last = last_price(t)
        except Exception:
            log.error("price failed", ticker=t); lines.append(f"{t}: אין מחיר עדכני"); continue
        x = pnl(p, last); total += x; invested += p["usd"]
        lines.append(f"{t}: נכנס {p['opened']} ב-{p['entry']:.2f}, עכשיו {last:.2f}, {money(x, p['usd'])}")
    if closed:
        lines.append("\nנסגרו לאחרונה:")
        for t, p in sorted(closed, key=lambda x: x[1]["closed"])[-10:]:
            lines.append(f"{t}: {p['opened']} עד {p['closed']}, {RESULT.get(p['result'], p['result'])}, "
                         f"{money(pnl(p), p['usd'])}")
        done = [pnl(p) for _, p in closed]; done_usd = sum(p["usd"] for _, p in closed)
        total += sum(done); invested += done_usd
        lines.append(f"\nסגורות: {len(done)}, הצלחה {sum(x > 0 for x in done) / len(done):.0%}, "
                     f"סך הכל {money(sum(done), done_usd)}")
    if invested:
        lines.append(f"כולל פתוחות: {money(total, invested)}")
    return "\n".join(lines)

def main():
    with RunLock(C.LOCKS["report"], log):
        with tx() as cur:
            cur.execute("SELECT id, data FROM paper_trades")
            trades = dict(cur.fetchall())
    log.info("report", trades=len(trades))
    if not trades:
        telegram("דוח מסחר וירטואלי: עדיין אין עסקאות.", log); return
    telegram(build(trades, lambda t: float(data.daily(t, "5d").Close.iloc[-1])), log)

if __name__ == "__main__":
    main()
