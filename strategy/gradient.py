"""גרדיאנט צבע לפי מיקום המחיר בין סטופ, כניסה ויעדים.
אדום: רחוק מתחת לכניסה או בהפסד. כתום/צהוב: במחיר הכניסה או מעט מעליו.
ירוק הולך ומתחזק ככל שמתקרבים ליעד 1 ואז ליעד 2."""

ENTRY_SCORE = 0.38     # ציון בכניסה עצמה, נותן גוון כתום-צהוב

def _clamp(x):
    return max(0.0, min(1.0, x))

def position_score(price, stop, entry, tp1, tp2=None):
    """0 = בסטופ או מתחתיו, ENTRY_SCORE = בכניסה, 0.8 = ביעד 1, 1 = ביעד 2 ומעלה."""
    if None in (price, stop, entry, tp1) or not (stop < entry < tp1):
        return None
    tp2 = tp2 if tp2 and tp2 > tp1 else tp1 + (tp1 - entry)
    if price <= stop:
        return 0.0
    if price < entry:
        return ENTRY_SCORE * (price - stop) / (entry - stop)
    if price < tp1:
        return ENTRY_SCORE + (0.8 - ENTRY_SCORE) * (price - entry) / (tp1 - entry)
    if price < tp2:
        return 0.8 + 0.2 * (price - tp1) / (tp2 - tp1)
    return 1.0

def color(price, stop, entry, tp1, tp2=None):
    """מחזיר dict עם score וצבע CSS, או None בלי סטאפ."""
    score = position_score(price, stop, entry, tp1, tp2)
    if score is None:
        return None
    hue = round(score * 135)                    # 0 אדום, ~51 צהוב בכניסה, 135 ירוק עמוק
    return dict(score=round(score, 3), hue=hue,
                css=f"hsl({hue} 75% 45%)", soft=f"hsl({hue} 75% 45% / 0.16)")
