"""כל משיכת הנתונים במקום אחד."""
import os
from datetime import datetime, timedelta, timezone
from io import StringIO
import pandas as pd, requests, yfinance as yf
from core.utils import retry

def _flat(df):
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return df.dropna()

def daily(ticker, period="1y"):
    return _flat(retry(lambda: yf.download(ticker, period=period, interval="1d",
                 progress=False, auto_adjust=True), what=ticker))

def daily_many(tickers, period):
    """מחזיר {ticker: DataFrame} להורדה מרוכזת."""
    data = retry(lambda: yf.download(tickers, period=period, interval="1d", group_by="ticker",
                 progress=False, auto_adjust=True, threads=True), what=f"{len(tickers)} tickers")
    have = set(data.columns.get_level_values(0))
    return {t: data[t].dropna() for t in tickers if t in have}

def market_cap(ticker):
    return retry(lambda: yf.Ticker(ticker).fast_info["marketCap"], what=f"mcap {ticker}")

def quote(ticker):
    """מחיר אחרון + שיא ושפל אחרונים. Alpaca אם יש מפתחות, אחרת yfinance."""
    key, sec = os.getenv("ALPACA_KEY"), os.getenv("ALPACA_SECRET")
    if key and sec:
        def get():
            # נרות דקה של 10 הדקות האחרונות, כדי לא לפספס נגיעה בין בדיקה לבדיקה
            sym = ticker.replace("-", ".")            # BRK-B ב-Yahoo הוא BRK.B ב-Alpaca
            start = (datetime.now(timezone.utc) - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
            r = requests.get(f"https://data.alpaca.markets/v2/stocks/{sym}/bars",
                             params={"timeframe": "1Min", "start": start, "feed": os.getenv("ALPACA_FEED", "iex")},
                             headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": sec}, timeout=10)
            r.raise_for_status(); bars = r.json().get("bars") or []
            if not bars:
                return None                           # אין עסקאות ב-IEX, עוברים ל-yfinance
            return dict(last=bars[-1]["c"], high=max(b["h"] for b in bars),
                        low=min(b["l"] for b in bars), src="alpaca")
        q = retry(get, what=f"alpaca {ticker}")
        if q:
            return q
    df = _flat(retry(lambda: yf.download(ticker, period="1d", interval="5m",
               progress=False, auto_adjust=True), what=ticker))
    if df.empty:
        raise ValueError(f"no intraday data for {ticker}")
    last2 = df.tail(2)
    return dict(last=float(df.Close.iloc[-1]), high=float(last2.High.max()),
                low=float(last2.Low.min()), src="yfinance")

def sp500_nasdaq100():
    hdr = {"User-Agent": "Mozilla/5.0"}
    def table(url, col):
        html = requests.get(url, headers=hdr, timeout=20).text
        for t in pd.read_html(StringIO(html)):
            if col in t.columns:
                return t[col].astype(str).tolist()
        return []
    sp = retry(lambda: table("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", "Symbol"), what="sp500")
    nq = retry(lambda: table("https://en.wikipedia.org/wiki/Nasdaq-100", "Ticker"), what="nasdaq100")
    return sorted({t.replace(".", "-").strip() for t in sp + nq if t.strip()})
