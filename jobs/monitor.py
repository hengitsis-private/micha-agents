"""מעקב תוך-יומי, כל 10 דקות בשעות המסחר. מכונת מצבים לכל מניה:
waiting -> in_position -> tp1 -> closed (או cancelled לפני כניסה).
התראה נשלחת רק כשהמצב משתנה."""
import time
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import config as C
from core.log import Logger, RUN_ID
from core.db import RunLock, tx, dumps
from core.notify import telegram
from core import data
from strategy.indicators import prepare
from strategy.exits import trailing_stop
from strategy import paper

log = Logger("monitor")
NY = ZoneInfo("America/New_York")
DONE = ("closed", "cancelled")

def market_open():
    now = datetime.now(NY)
    return now.weekday() < 5 and (now.hour, now.minute) >= (9, 30) and now.hour < 16

def today():
    return datetime.now(NY).date().isoformat()

def trading_days_since(date_str):
    return int(np.busday_count(np.datetime64(date_str), np.datetime64(today())))   # בלי חגים

def new_trail(t, current):
    d, _, _ = prepare(data.daily(t, "3mo"))
    return trailing_stop(d, len(d) - 1, current)

def step(t, c, s, q):
    """מחזיר (מצב חדש, הודעה או None)."""
    st, p = s.get("status", "waiting"), (lambda x: round(x, 2))
    if st == "waiting":
        if q["low"] <= c["stop"]:
            return {**s, "status": "cancelled"}, f"{t}: ירדה מתחת לסטופ {p(c['stop'])} לפני כניסה. הסטאפ בוטל."
        entered = (q["high"] >= c["entry"] if c["entry_type"] == "breakout"
                   else q["low"] <= c["entry"] * (1 + C.ENTRY_TOL))
        if entered:
            how = "פריצה" if c["entry_type"] == "breakout" else "אזור כניסה"
            return ({**s, "status": "in_position", "stop": c["stop"], "entered_date": today(), "peak": q["high"]},
                    f"{t} ({c['type']}): {how} ב-{p(q['last'])}. סטופ {p(c['stop'])}, "
                    f"יעד 1 {p(c['tp1'])}, יעד 2 {p(c['tp2'])}. דרגה {c['letter']}.")
    elif st == "in_position":
        if trading_days_since(s["entered_date"]) >= c.get("time_stop", C.TIME_STOP_DAYS):
            return ({**s, "status": "closed", "result": "time_stop"},
                    f"{t}: עברו {c.get('time_stop', C.TIME_STOP_DAYS)} ימי מסחר בלי יעד 1. הסטאפ נגמר, יציאה ב-{p(q['last'])}.")
        if q["low"] <= s["stop"]:
            return {**s, "status": "closed", "result": "stop"}, f"{t}: נפגע סטופ {p(s['stop'])}. הסטאפ נסגר."
        if q["high"] >= c["tp1"]:
            return ({**s, "status": "tp1", "stop": max(s["stop"], c["entry"])},
                    f"{t}: יעד 1 {p(c['tp1'])}. מימוש חצי, הסטופ עולה לכניסה {p(c['entry'])}.")
    elif st == "tp1":
        if c["backtest"]["method"] == "bulkowski" and q["high"] > s.get("peak", 0):
            s = {**s, "peak": q["high"], "stop": new_trail(t, s["stop"])}
        if q["high"] >= c["tp2"]:
            return {**s, "status": "closed", "result": "tp2"}, f"{t}: יעד 2 {p(c['tp2'])}. הסטאפ הושלם."
        if q["low"] <= s["stop"]:
            return ({**s, "status": "closed", "result": "trail_stop"},
                    f"{t}: נפגע הסטופ הנגרר {p(s['stop'])}. היתרה נסגרה.")
    return s, None

def main():
    if not market_open():
        log.info("market closed, skipping"); return
    start, alerts, errors, trades = time.time(), [], 0, {}
    with RunLock(C.LOCKS["monitor"], log):
        with tx() as cur:
            cur.execute("SELECT ticker, data FROM trade_candidates"); cands = dict(cur.fetchall())
            cur.execute("SELECT ticker, state FROM monitor_state"); states = dict(cur.fetchall())
        for t, c in cands.items():
            s = states.get(t, {"status": "waiting"})
            if s.get("status") in DONE: continue
            try:
                q = data.quote(t)
                new, msg = step(t, c, s, q)
                p = paper.update(s.get("paper"), s.get("status"), new, c, q, today())
                if p:
                    new = {**new, "paper": p}; trades[f"{t}|{p['opened']}"] = (t, p)
                    if msg and p["status"] == "closed":
                        msg += f" וירטואלי: {paper.money(paper.pnl(p), p['usd'])}."
                log.info("checked", ticker=t, status=new["status"], last=q["last"], src=q["src"])
                if msg:
                    alerts.append(msg); log.info("state change", ticker=t, frm=s.get("status"), to=new["status"])
                states[t] = new
            except Exception:
                errors += 1; log.error("ticker failed", ticker=t)
        with tx() as cur:
            for t, s in states.items():
                cur.execute("""INSERT INTO monitor_state (ticker, state, updated_at) VALUES (%s, %s, now())
                               ON CONFLICT (ticker) DO UPDATE SET state = EXCLUDED.state, updated_at = now()""",
                            (t, dumps(s)))
            for tid, (t, p) in trades.items():    # אותה טרנזקציה, כך שהמצב והעסקה תמיד תואמים
                cur.execute("""INSERT INTO paper_trades (id, ticker, status, opened, closed, usd, realized, data)
                               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                               ON CONFLICT (id) DO UPDATE SET status = EXCLUDED.status, closed = EXCLUDED.closed,
                               realized = EXCLUDED.realized, data = EXCLUDED.data, updated_at = now()""",
                            (tid, t, p["status"], p["opened"], p["closed"], p["usd"], p["realized"], dumps(p)))
    if alerts: telegram("\n".join(alerts), log)
    log.info("monitor finished", tickers=len(cands), alerts=len(alerts), errors=errors,
             seconds=round(time.time() - start, 1))
    if cands and errors == len(cands):
        telegram(f"המעקב התוך-יומי נכשל. run_id: {RUN_ID}", log)

if __name__ == "__main__":
    main()
