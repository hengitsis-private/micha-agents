"""תבניות פריצה בהשראת Bulkowski. הכניסה רק בפריצה מעל הקו."""
from strategy.indicators import trend_ok
from strategy.exits import build_plan

def _breakout(d, i, kind, line, base_low, height):
    return build_plan(d, i, kind=kind, entry_type="breakout", entry=float(line),
                      base_low=float(base_low) * 0.995, height=float(height), signals=[kind])

def flag(d, i):
    """עלייה של 15%+ ב-15 ימים לכל היותר, ואחריה 5–20 ימי דשדוש שמתקנים עד 50%."""
    for n in range(5, 21):
        p = i - n
        if p < 20: break
        fl, peak = d.iloc[p + 1:i + 1], d.High.iloc[p]
        start = d.Low.iloc[max(0, p - 15):p].min()
        pole = peak - start
        if start <= 0 or pole / start < 0.15: continue
        if fl.High.max() > peak or peak - fl.Low.min() > 0.5 * pole: continue
        return _breakout(d, i, "דגל", peak, fl.Low.min(), pole)
    return None

def cup_handle(d, i):
    """ספל בעומק 12%–35%, צד ימין עד 5% משפת שמאל, וידית של עד 12% בחצי העליון."""
    for n in range(5, 21):
        rr = i - n
        if rr < 160: break
        handle, right = d.iloc[rr + 1:i + 1], d.High.iloc[rr]
        if handle.High.max() > right: continue
        for cup_len in (30, 50, 80, 110, 150):
            win = d.iloc[rr - cup_len:rr + 1]
            left, low = win.High.iloc[:cup_len // 3].max(), win.Low.min()
            if not (0.12 <= (left - low) / left <= 0.35) or right < left * 0.95: continue
            h_low = handle.Low.min()
            if (right - h_low) / right > 0.12 or h_low < low + 0.5 * (left - low): continue
            return _breakout(d, i, "ספל וידית", right, h_low, left - low)
    return None

def flat_base(d, i):
    """15–40 ימים בטווח של עד 15%, שתי נגיעות בתקרה לפחות, מחיר בשליש העליון."""
    for n in (40, 30, 20, 15):
        if i < n: break
        b = d.iloc[i - n + 1:i + 1]
        top, bot = b.High.max(), b.Low.min()
        if (top - bot) / top > 0.15 or (b.High >= top * 0.98).sum() < 2: continue
        if d.Close.iloc[i] < bot + (top - bot) * 2 / 3: continue
        return _breakout(d, i, "בסיס שטוח", top, bot, top - bot)
    return None

def pattern_setups(d, i):
    if not trend_ok(d, i):
        return []
    return [s for s in (flag(d, i), cup_handle(d, i), flat_base(d, i)) if s]
