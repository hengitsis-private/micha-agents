"""ניתוח בוקר: לפני הפתיחה שולח את המועמדים ואת מצב הפוזיציות הפתוחות."""
import config as C
from core.log import Logger
from core.db import RunLock, tx
from core.notify import telegram
from jobs.grade import format_candidate
from strategy import watchlist

log = Logger("morning")
STATUS = {"waiting": "ממתין לכניסה", "in_position": "בפוזיציה", "tp1": "אחרי יעד 1"}

def main():
    with RunLock(C.LOCKS["morning"], log):
        with tx() as cur:
            cur.execute("""SELECT c.ticker, c.data, COALESCE(m.state->>'status', 'waiting'), m.state->>'stop'
                           FROM trade_candidates c LEFT JOIN monitor_state m USING (ticker)""")
            rows = cur.fetchall()
            cur.execute("SELECT data FROM personal_watchlist")
            personal = [r[0] for r in cur.fetchall()]
    active = [(t, d, st, stop) for t, d, st, stop in rows if st in STATUS]
    parts = []
    for t, d, st, stop in active:
        line = f"[{STATUS[st]}]"
        if stop: line += f" סטופ נוכחי {round(float(stop), 2)}"
        parts.append(line + "\n" + format_candidate(d))
    if personal:
        order = {m["ticker"]: n for n, m in enumerate(watchlist.personal())}
        personal.sort(key=lambda r: order.get(r["ticker"], 99))
        parts.append("רשימה אישית:\n" + "\n".join(watchlist.format_row(r) for r in personal))
    if not parts:
        telegram("בוקר טוב. אין היום מועמדים פעילים.", log); return
    telegram("בוקר טוב. המועמדים להיום:\n\n" + "\n\n".join(parts), log)
    log.info("morning sent", active=len(active))

if __name__ == "__main__":
    main()
