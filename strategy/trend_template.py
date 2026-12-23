"""ארבעת תנאי המגמה המרכזיים מתוך ה-Trend Template של Minervini.
הסורק וה-backtest משתמשים באותה הגדרה. ה-RS מחושב להצגה בלבד ואינו מסנן."""
import pandas as pd
import config as C

def rs_score(close):
    """תשואה משוקללת בסגנון IBD: 40% לרבעון האחרון, 20% לכל אחד משלושת הקודמים."""
    if len(close) < 253: return None
    q = lambda a, b: close.iloc[-a] / close.iloc[-b] - 1
    return 0.4 * q(1, 63) + 0.2 * q(63, 126) + 0.2 * q(126, 189) + 0.2 * q(189, 252)

def rs_percentiles(frames):
    """{ticker: df} -> {ticker: אחוזון 0–100} מול כל המניות שנסרקו."""
    scores = {t: rs_score(df["Close"]) for t, df in frames.items()}
    s = pd.Series({t: v for t, v in scores.items() if v is not None})
    return (s.rank(pct=True) * 100).round().to_dict()

def conditions(df):
    """{שם תנאי: סדרה של אמת/שקר לכל יום}. שינוי כאן חל גם על הסורק וגם על ה-backtest."""
    c = df["Close"]
    ma150, ma200 = c.rolling(150).mean(), c.rolling(200).mean()
    return {
        "tt1_above_150_200": (c > ma150) & (c > ma200),
        "tt2_150_above_200": ma150 > ma200,
        "tt3_200_rising":    ma200 > ma200.shift(C.MA200_RISING_DAYS),
        "tt4_near_high":     c >= df["High"].rolling(252).max() * (1 - C.MAX_FROM_HIGH),
    }

def passes(df):
    """לכל יום: האם כל התנאים התקיימו."""
    return pd.concat(conditions(df), axis=1).all(axis=1)

def check(df):
    """מחזיר את שם התנאי הראשון שנכשל היום, או None אם כולם עברו."""
    return next((name for name, ok in conditions(df).items() if not ok.iloc[-1]), None)
