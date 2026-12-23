"""אינדיקטורים. הכל מבט לאחור בלבד, כדי שה-backtest לא ישתמש במידע מהעתיד."""
import numpy as np, pandas as pd
import config as C

def prepare(df):
    """מוסיף עמודות אינדיקטורים ומחזיר (d, swing_lows, swing_highs).
    נקודת קיצון במקום p מאושרת רק ביום p + SWING_WINDOW."""
    d = df.copy(); c = d["Close"]; w = C.SWING_WINDOW
    for n in (20, 50, 150, 200):
        d[f"ma{n}"] = c.rolling(n).mean()
    d["ma150_slope"] = d["ma150"].diff(10)
    tr = pd.concat([d.High - d.Low, (d.High - c.shift()).abs(), (d.Low - c.shift()).abs()], axis=1).max(axis=1)
    d["atr"] = tr.rolling(14).mean()
    d["hl22"] = (d.High - d.Low).rolling(C.VOL_DAYS).mean()
    d["vol20"] = d.Volume.rolling(20).mean()
    # מצב ה-Trend Template בכל יום (בלי RS), כדי לבדוק בעבר רק ימים שהסורק היה מעביר
    hi52, lo52 = d.High.rolling(252).max(), d.Low.rolling(252).min()
    d["tt"] = ((c > d.ma50) & (d.ma50 > d.ma150) & (d.ma150 > d.ma200) & (d.ma200 > d.ma200.shift(21))
               & (c >= lo52 * 1.30) & (c >= hi52 * 0.75))
    sl = np.where(d.Low == d.Low.rolling(2 * w + 1, center=True).min())[0]
    sh = np.where(d.High == d.High.rolling(2 * w + 1, center=True).max())[0]
    return d, sl, sh

def confirmed_swings(d, i, sl, sh):
    """השפלים והשיאים שכבר היו ידועים ביום i."""
    w = C.SWING_WINDOW
    return d.Low.values[sl[sl <= i - w]], d.High.values[sh[sh <= i - w]]

def trend_ok(d, i):
    """שיטת מיכו: מחיר מעל ממוצע 150 והממוצע עולה."""
    r = d.iloc[i]
    return not np.isnan(r.ma150) and not np.isnan(r.ma150_slope) and r.Close > r.ma150 and r.ma150_slope > 0

def vol_stop(d, i):
    """סטופ התנודתיות של Bulkowski: השפל פחות פי 2 מהטווח היומי הממוצע של 22 יום."""
    hl = d.hl22.iloc[i]
    return None if np.isnan(hl) else float(d.Low.iloc[i] - C.VOL_MULT * hl)
