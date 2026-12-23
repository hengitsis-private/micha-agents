"""מסחר וירטואלי: מה היה קורה אם היית שם PAPER_USD דולר בכל סטאפ.
חישוב בלבד, בלי כסף אמיתי ובלי פקודות לברוקר. לא כולל עמלות ומס."""
import config as C

def update(paper, old_status, new, c, q, day):
    """מקבל את העסקה הקיימת (או None) ואת מעבר המצב, ומחזיר את העסקה המעודכנת."""
    st = new["status"]
    if st == old_status:
        return paper
    if st == "in_position":                       # כניסה במחיר השוק ברגע ההתראה
        price = float(q["last"])
        return dict(status="open", type=c["type"], letter=c["letter"], usd=C.PAPER_USD,
                    entry=price, qty=C.PAPER_USD / price, left=C.PAPER_USD / price,
                    realized=0.0, opened=day, closed=None, result=None, exits=[])
    if not paper or paper["status"] != "open":
        return paper
    if st == "tp1":
        return _sell(paper, paper["qty"] / 2, c["tp1"], "tp1", day)
    if st == "closed":
        result = new["result"]
        price = {"tp2": c["tp2"], "time_stop": q["last"]}.get(result)
        if price is None:                         # סטופ: אם המחיר כבר נמוך יותר, יוצאים בו
            price = min(new["stop"], q["last"])
        p = _sell(paper, paper["left"], price, result, day)
        return {**p, "status": "closed", "closed": day, "result": result, "left": 0.0}
    return paper

def _sell(p, qty, price, why, day):
    price = float(price)
    return {**p, "left": p["left"] - qty, "realized": p["realized"] + qty * (price - p["entry"]),
            "exits": p["exits"] + [dict(day=day, qty=qty, price=price, why=why)]}

def pnl(p, last=None):
    """רווח בדולרים: מה שמומש, ועוד מה שפתוח לפי המחיר האחרון."""
    return p["realized"] + (p["left"] * (last - p["entry"]) if last is not None else 0.0)

def money(x, usd):
    return f"{'+' if x >= 0 else '-'}${abs(x):.2f} ({x / usd * 100:+.1f}%)"
