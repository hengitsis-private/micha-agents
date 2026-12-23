"""סורק: S&P 500 + Nasdaq 100, לפי Trend Template, מבנה מגמה, מחזור ושווי שוק.
רץ אחרי הסגירה. שומר את הרשימה בטבלת watchlist."""
import time
import config as C
from core.log import Logger, RUN_ID
from core.db import RunLock, tx, dumps
from core.notify import telegram
from core import data
from strategy.indicators import prepare, confirmed_swings
from strategy import trend_template as tt

log = Logger("scan")

def download_all(tickers):
    frames = {}
    for i in range(0, len(tickers), C.SCAN_BATCH):
        batch = tickers[i:i + C.SCAN_BATCH]
        try:
            frames.update(data.daily_many(batch, C.SCAN_PERIOD))
        except Exception:
            log.error("batch failed", batch_start=i)
        time.sleep(2)
    return frames

def check(t, df, rs_pct):
    """מחזיר (True, שורה) או (False, סיבת הפסילה)."""
    if len(df) < 253:
        return False, "not_enough_data"
    c = df["Close"]
    if float((c * df["Volume"]).tail(20).mean()) < C.MIN_DOLLAR_VOL:
        return False, "low_volume"
    failed = tt.check(df, rs_pct)
    if failed:
        return False, failed
    d, sl, sh = prepare(df)
    lows, highs = confirmed_swings(d, len(d) - 1, sl, sh)
    if len(lows) < 2 or lows[-1] <= lows[-2]: return False, "no_higher_lows"
    if len(highs) < 2 or highs[-1] <= highs[-2]: return False, "no_higher_highs"
    mcap = data.market_cap(t)                     # הכי יקר, לכן אחרון
    if not mcap or mcap < C.MIN_MCAP:
        return False, "small_mcap"
    price = float(c.iloc[-1])
    return True, dict(ticker=t, price=round(price, 2), mcap_b=round(mcap / 1e9, 1), rs=rs_pct,
                      pct_from_high=round((price / float(df.High.tail(252).max()) - 1) * 100, 1),
                      pct_from_ma20=round((price / float(d.ma20.iloc[-1]) - 1) * 100, 1))

def save(rows):
    with tx() as cur:                             # הרשימה מתחלפת בבת אחת
        cur.execute("DELETE FROM watchlist")
        for r in rows:
            cur.execute("INSERT INTO watchlist (ticker, data, run_id) VALUES (%s, %s, %s)",
                        (r["ticker"], dumps(r), RUN_ID))

def main():
    start = time.time()
    with RunLock(C.LOCKS["scan"], log):
        tickers = data.sp500_nasdaq100()
        log.info("universe loaded", count=len(tickers))
        frames = download_all(tickers)
        rs = tt.rs_percentiles(frames)
        passed, reasons, failed = [], {}, 0
        for t, df in frames.items():
            try:
                ok, res = check(t, df, rs.get(t))
                if ok:
                    passed.append(res)
                else:
                    reasons[res] = reasons.get(res, 0) + 1
                    log.info("rejected", ticker=t, reason=res)
            except Exception:
                failed += 1; log.error("ticker failed", ticker=t)
        passed.sort(key=lambda r: abs(r["pct_from_ma20"]))
        if passed:
            save(passed)
    log.info("scan finished", scanned=len(frames), passed=len(passed), failed=failed,
             reasons=reasons, seconds=round(time.time() - start, 1))
    if passed:
        telegram(f"הסורק מצא {len(passed)} מניות: " + ", ".join(r["ticker"] for r in passed[:20]), log)
    else:
        telegram(f"הסורק לא מצא מניות או נכשל. run_id: {RUN_ID}", log)

if __name__ == "__main__":
    main()
