"""ציון: איכות (0–100), סיכון, צפי רווח, ודרגה A/B/C.
הציון מודד כמה אותות מתלכדים. הוא לא הסתברות להצלחה."""
import config as C

def grade(s):
    q = 40 + 15 * len(s["signals"])
    if s["entry_type"] == "breakout": q += 15     # תבנית מוכרת
    if s["vol_ratio"] > 1.2: q += 10              # מחזור מעל הממוצע
    if s["entry"] / s["ma150"] - 1 > 0.25: q -= 10   # מתוח מדי מעל הממוצע
    q = max(0, min(100, q))

    e, stop = s["entry"], s["stop"]
    risk_pct = (e - stop) / e * 100
    atr_pct = s["atr"] / e * 100
    risk = ("נמוך" if risk_pct < 4 and atr_pct < 2.5 else
            "גבוה" if risk_pct > 8 or atr_pct > 4 else "בינוני")
    rr = (s["tp1"] - e) / (e - stop)

    if q >= C.GRADE_A["quality"] and rr >= C.GRADE_A["rr"] and risk != "גבוה": letter = "A"
    elif q >= C.GRADE_B["quality"] and rr >= C.GRADE_B["rr"]: letter = "B"
    else: letter = "C"
    if risk_pct > C.MAX_RISK_PCT:                 # סיכון גבוה מדי = הורדת דרגה
        letter = {"A": "B", "B": "C"}.get(letter, "C")

    return dict(quality=q, risk=risk, risk_pct=round(risk_pct, 1), rr=round(rr, 2), letter=letter,
                gain1_pct=round((s["tp1"] / e - 1) * 100, 1),
                gain2_pct=round((s["tp2"] / e - 1) * 100, 1))
