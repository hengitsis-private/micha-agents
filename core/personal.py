"""קונפיגורציית הרשימה האישית ב-Postgres (טבלת personal_config).

המקור האמיתי אחרי המעבר הוא ה-DB: סטטוס, הערות ושדות פוזיציה נערכים
מהדשבורד בלי שינוי קוד ובלי דיפלוי. config.PERSONAL_WATCHLIST נשאר
כזרע ראשוני (seed) וכ-fallback אם אין DATABASE_URL, הטבלה ריקה או
ה-DB לא זמין — הסורק לא נופל בגלל קונפיג.

שדות הפוזיציה באותה טבלה ולא בטבלה נפרדת: פוזיציה אחת לכל מניה
ברשימה, בלי היסטוריית עסקאות (זו לא מערכת ביצוע). אם בעתיד תהיה
יותר מפוזיציה אחת למניה, מפצלים אז.
"""
import os
from datetime import date
from decimal import Decimal

import config as C
from core import db
from core.log import Logger

log = Logger("personal_config")

STATUSES = ("held", "watching")
POSITION_FIELDS = ("shares", "entry_price", "entry_date",
                   "stop_price", "tp1", "tp2", "plan_note")
EDITABLE_FIELDS = ("status", "note") + POSITION_FIELDS
COLUMNS = ("ticker", "status", "sector", "desc", "note", "display",
           "sort_order", "active") + POSITION_FIELDS

# תיקוני זרע חד-פעמיים מעל הקונפיג, נכון ל-2027-01-01 (אישור חן):
# IBIT נמכרה ב-31.12.2026; ABT נקנתה ב-30.12.2026, 3 מניות ב-113.
SEED_OVERRIDES = {
    "IBIT": dict(status="watching", note="נמכרה 31.12.2026"),
    "ABT": dict(status="held", shares=3, entry_price=113.0,
                entry_date="2026-12-30", stop_price=102.89,
                tp1=119.06, tp2=129.24,
                plan_note="למכור חצי ביעד 1 ולהעלות סטופ לכניסה"),
}


def seed_rows(metas=None):
    """שורות זרע מהקונפיג (+תיקוני הזרע), מנורמלות לסכמת הטבלה."""
    metas = C.PERSONAL_WATCHLIST if metas is None else metas
    rows = []
    for i, meta in enumerate(metas[:C.PERSONAL_WATCHLIST_MAX]):
        row = {k: meta.get(k) for k in COLUMNS}
        row.update(ticker=meta["ticker"], status=meta.get("status", "watching"),
                   sector=meta.get("sector", ""), desc=meta.get("desc", ""),
                   note=meta.get("note", ""), display=meta.get("display"),
                   sort_order=i, active=True)
        row.update(SEED_OVERRIDES.get(meta["ticker"], {}))
        rows.append(row)
    return rows


def config_rows():
    """שורות ה-fallback מהקונפיג, באותו מבנה כמו שורות ה-DB."""
    return seed_rows()


def _clean(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, date):
        return value.isoformat()
    return value


def _row_dict(values):
    return {k: _clean(v) for k, v in zip(COLUMNS, values)}


def order_rows(rows):
    """מוחזקות קודם, ובתוך כל קבוצה לפי סדר הרשימה המקורי."""
    return sorted(rows, key=lambda r: (r.get("status") != "held",
                                       r.get("sort_order", 0)))


def _cols():
    # "desc" מילה שמורה ב-SQL, מצטטים את כל שמות העמודות.
    return ", ".join(f'"{k}"' for k in COLUMNS)


def ensure_seeded(cur, rows=None):
    """זריעה אידמפוטנטית: ON CONFLICT DO NOTHING לא דורס עריכות מהדשבורד."""
    cols = _cols()
    marks = ", ".join(["%s"] * len(COLUMNS))
    for row in (seed_rows() if rows is None else rows):
        cur.execute(
            f"INSERT INTO personal_config ({cols}) VALUES ({marks}) "
            "ON CONFLICT (ticker) DO NOTHING",
            [row.get(k) for k in COLUMNS])


def fetch_rows(cur):
    cur.execute(
        f"SELECT {_cols()} FROM personal_config "
        "WHERE active ORDER BY sort_order, ticker")
    return [_row_dict(v) for v in cur.fetchall()]


def load():
    """מחזיר (שורות, מקור): 'db' או 'config' ב-fallback עם אזהרה בלוג."""
    if not os.getenv("DATABASE_URL"):
        log.warn("personal_config: אין DATABASE_URL, קורא רשימה אישית מ-config.py")
        return order_rows(config_rows()), "config"
    try:
        with db.tx() as cur:
            ensure_seeded(cur)
            rows = fetch_rows(cur)
    except Exception as e:
        log.warn(f"personal_config: קריאה מה-DB נכשלה ({e}), fallback ל-config.py")
        return order_rows(config_rows()), "config"
    if not rows:
        log.warn("personal_config: הטבלה ריקה, fallback ל-config.py")
        return order_rows(config_rows()), "config"
    return order_rows(rows[:C.PERSONAL_WATCHLIST_MAX]), "db"


def _number(value, field, positive=True):
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} חייב להיות מספר")
    if positive and num <= 0:
        raise ValueError(f"{field} חייב להיות חיובי")
    return num


def validate_update(fields):
    """מנקה ומאמת שדות עריכה מהדשבורד. מחזיר dict מוכן ל-UPDATE."""
    if not isinstance(fields, dict):
        raise ValueError("גוף הבקשה חייב להיות אובייקט")
    unknown = set(fields) - set(EDITABLE_FIELDS)
    if unknown:
        raise ValueError(f"שדות לא מוכרים: {', '.join(sorted(unknown))}")
    out = {}
    if "status" in fields:
        if fields["status"] not in STATUSES:
            raise ValueError("status חייב להיות held או watching")
        out["status"] = fields["status"]
    for field in ("shares", "entry_price", "stop_price", "tp1", "tp2"):
        if field in fields:
            out[field] = _number(fields[field], field)
    if "entry_date" in fields:
        value = fields["entry_date"]
        if value is None or (isinstance(value, str) and not value.strip()):
            out["entry_date"] = None
        else:
            try:
                out["entry_date"] = date.fromisoformat(str(value)).isoformat()
            except ValueError:
                raise ValueError("entry_date חייב להיות תאריך YYYY-MM-DD")
    for field in ("note", "plan_note"):
        if field in fields:
            value = "" if fields[field] is None else str(fields[field]).strip()
            if len(value) > 500:
                raise ValueError(f"{field} ארוך מדי (מקסימום 500 תווים)")
            out[field] = value
    if out.get("tp1") is not None and out.get("tp2") is not None \
            and out["tp2"] < out["tp1"]:
        raise ValueError("יעד 2 לא יכול להיות מתחת ליעד 1")
    if not out:
        raise ValueError("אין שדות לעדכון")
    return out


def update(cur, ticker, fields):
    """מעדכן שורה אחת ומחזיר אותה. LookupError אם הטיקר לא ברשימה."""
    clean = validate_update(fields)
    assignments = ", ".join(f'"{k}" = %s' for k in clean)
    cur.execute(
        f"UPDATE personal_config SET {assignments}, updated_at = now() "
        f"WHERE ticker = %s RETURNING {_cols()}",
        [*clean.values(), ticker])
    row = cur.fetchone()
    if row is None:
        raise LookupError(ticker)
    return _row_dict(row)


def update_via_db(ticker, fields):
    """עדכון מהדשבורד: זורע קודם (אם הטבלה חדשה) ואז מעדכן בטרנזקציה אחת."""
    if not os.getenv("DATABASE_URL"):
        raise RuntimeError("אין DATABASE_URL — עריכה מושבתת, הרשימה נקראת מ-config.py")
    with db.tx() as cur:
        ensure_seeded(cur)
        return update(cur, ticker, fields)
