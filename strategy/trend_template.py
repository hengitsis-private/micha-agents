"""שמונת התנאים של Minervini, עם קירוב לדירוג החוזק היחסי (RS)."""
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

def check(df, rs_pct):
    """מחזיר את שם התנאי הראשון שנכשל, או None אם כולם עברו."""
    c = df["Close"]; price = float(c.iloc[-1])
    ma50, ma150, ma200 = (c.rolling(n).mean() for n in (50, 150, 200))
    m50, m150, m200 = float(ma50.iloc[-1]), float(ma150.iloc[-1]), float(ma200.iloc[-1])
    hi52, lo52 = float(df.High.tail(252).max()), float(df.Low.tail(252).min())
    for name, ok in (
        ("tt1_above_150_200", price > m150 and price > m200),
        ("tt2_150_above_200", m150 > m200),
        ("tt3_200_rising",    m200 > float(ma200.iloc[-22])),
        ("tt4_50_above",      m50 > m150 and m50 > m200),
        ("tt5_above_50",      price > m50),
        ("tt6_30pct_off_low", price >= lo52 * 1.30),
        ("tt7_near_high",     price >= hi52 * 0.75),
        ("tt8_rs",            rs_pct is not None and rs_pct >= C.RS_MIN),
    ):
        if not ok:
            return name
    return None
