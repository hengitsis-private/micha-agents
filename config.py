"""כל הפרמטרים של המערכת במקום אחד. משנים כאן, לא בתוך הקוד."""

# --- סורק ---
MIN_MCAP = 2_000_000_000          # שווי שוק מינימלי בדולרים
MIN_DOLLAR_VOL = 20_000_000       # מחזור יומי ממוצע מינימלי בדולרים
MA200_RISING_DAYS = 21            # ממוצע 200 גבוה ממה שהיה לפני חודש
MAX_FROM_HIGH = 0.25              # עד כמה מתחת לשיא השנתי
SCAN_BATCH = 50                   # מניות בכל הורדה
SCAN_PERIOD = "14mo"

# --- אינדיקטורים ---
SWING_WINDOW = 5                  # ימים מכל צד לזיהוי שפל/שיא
VOL_DAYS = 22                     # חלון התנודתיות של Bulkowski

# --- סטאפ תיקון ---
NEAR_MA20_PCT = 0.02
NEAR_SUPPORT_PCT = 0.03
FIB_LOOKBACK = 120

# --- סטופים ויעדים ---
STRUCT_STOP_BUFFER = 0.99         # 1% מתחת לשפל
VOL_MULT = 2.0                    # מכפיל סטופ התנודתיות
MIN_STOP_ATR = 1.0                # סטופ קרוב מתנודה יומית אחת (ATR) לא נחשב
MAX_RISK_PCT = 8.0                # סטופ רחוק מזה = אין סטאפ
MIN_RR_TARGET = 2.0               # יעד ברירת מחדל ביחידות סיכון

# --- תוכניות יציאה לתבניות פריצה ---
# tp1, tp2: כפולות של גובה התבנית. days: עצירת זמן. rr_on: מול איזה יעד נמדד יחס סיכוי-סיכון.
EXIT_PLANS = {
    "half":     dict(label="הקיימת (חצי גובה)",        tp1=0.5, tp2=1.0, days=10, rr_on="tp1"),
    "half_rr2": dict(label="הקיימת, יחס מול יעד 2",    tp1=0.5, tp2=1.0, days=10, rr_on="tp2"),
    "full":     dict(label="גובה מלא, 10 ימים",        tp1=1.0, tp2=2.0, days=10, rr_on="tp1"),
    "full_20":  dict(label="גובה מלא, 20 ימים",        tp1=1.0, tp2=2.0, days=20, rr_on="tp1"),
}
EXIT_PLAN = "half"                # התוכנית שבשימוש בפועל
COMPARE_PLANS = True              # השוואת תוכניות רק ביום ה-backtest השבועי, לא כל יום
CONTROLS = 3                      # כניסות אקראיות להשוואה, לכל עסקה

# --- ציון ---
GRADE_A = dict(quality=75, rr=2.0)
GRADE_B = dict(quality=55, rr=1.5)

# --- ניהול עסקה ---
TIME_STOP_DAYS = 10               # ימי מסחר בלי יעד 1
MAX_HOLD_DAYS = 30
BREAKOUT_TRIGGER_DAYS = 5         # כמה ימים מחכים לפריצה
ENTRY_TOL = 0.01                  # אזור כניסה בסטאפ תיקון

# --- מסחר וירטואלי ---
PAPER_USD = 200                   # דולרים לכל עסקה וירטואלית

# --- Backtest ---
BT_YEARS = "5y"
MARKET_FILTER = False             # True = לאשר סטאפים רק כשה-S&P מעל ממוצע 200
BT_POOL_SIZE = 100                # כמה מניות מהמדד נכנסות לבדיקה המשותפת
BT_POOL_SEED = 7                  # אותו מדגם בכל יום, כדי שהתוצאות יהיו יציבות
BT_MIN_POOL = 30                  # מינימום מקרים לסוג סטאפ בכל המדגם
BT_MIN_SAMPLES = 10               # מינימום מקרים במניה עצמה כדי להשפיע על הציון
BT_OWN_BONUS = 5                  # נקודות איכות, פלוס או מינוס, לפי עבר המניה עצמה
BT_MIN_AVG_R = 0.3
BT_MIN_WIN_RATE = 0.5

# --- רשימת מעקב אישית (עד 50) ---
# מניות ברשימה מופיעות בדוחות ובדשבורד עם מצב לכל אחת, בלי לעבור את שערי גילוי היקום.
PERSONAL_WATCHLIST_MAX = 50
PERSONAL_WATCHLIST = [
    dict(ticker="GOOGL", status="held",     sector="תוכנה/אינטרנט"),
    dict(ticker="AVGO",  status="held",     sector="מוליכים למחצה"),
    dict(ticker="NVDA",  status="held",     sector="מוליכים למחצה"),
    dict(ticker="IBIT",  status="held",     sector="קריפטו"),
    dict(ticker="PANW",  status="watching", sector="סייבר"),
    dict(ticker="ZS",    status="watching", sector="סייבר"),
    dict(ticker="OKTA",  status="watching", sector="סייבר"),
    dict(ticker="XOM",   status="watching", sector="אנרגיה"),
    dict(ticker="COP",   status="watching", sector="אנרגיה"),
    dict(ticker="LNG",   status="watching", sector="אנרגיה"),
    dict(ticker="WMB",   status="watching", sector="אנרגיה"),
    dict(ticker="CRM",   status="watching", sector="תוכנה", note="מתחת לממוצע 150 — מעקב בלבד"),
    dict(ticker="NOW",   status="watching", sector="תוכנה", note="מתחת לממוצע 150 — מעקב בלבד"),
    dict(ticker="RBRK",  status="watching", sector="סייבר"),
    dict(ticker="KO",    status="watching", sector="צריכה בסיסית"),
    dict(ticker="PG",    status="watching", sector="צריכה בסיסית"),
    dict(ticker="AMZN",  status="watching", sector="מסחר וענן"),
    dict(ticker="MCD",   status="watching", sector="מסעדות"),
    dict(ticker="LLY",   status="watching", sector="פארמה"),
    dict(ticker="V",     status="watching", sector="תשלומים"),
    dict(ticker="BRK-B", status="watching", sector="ביטוח והחזקות", display="BRK.B"),
    dict(ticker="RTX",   status="watching", sector="ביטחון"),
    dict(ticker="UNP",   status="watching", sector="רכבות"),
    dict(ticker="DIS",   status="watching", sector="מדיה", note="מתוחה — מעקב לתיקון"),
    dict(ticker="VZ",    status="watching", sector="תקשורת"),
]

# --- סטאפ נגיעה בממוצע 150 (שיטת מיכו) ---
MA150_TOUCH_MAX_DIST_ATR = 1.0    # מתבשל: המחיר בתוך ATR אחד מהממוצע
MA150_TOUCH_WAS_ABOVE_PCT = 0.05  # ב-10 הימים האחרונים היה לפחות 5% מעל הממוצע
MA150_TOUCH_LOW_TOL = 0.01        # נגיעה: השפל היומי בתוך 1% מעל הממוצע

# --- ריכוך שערים ---
BACKTEST_ADVISORY = True          # פסיקת ה-backtest מוצגת ליד הסטאפ, לא מסתירה סטאפ A/B
GRADE_C_IN_SUMMARY = True         # דרגה C מופיעה בסיכום היומי, לא בהתראה מיידית ולא נזרקת
BT_WEEKDAY = 4                    # יום ה-backtest המלא השבועי (0=שני ... 4=שישי, UTC של grade)
BT_CACHE_MAX_DAYS = 8             # אם אין מטמון טרי מזה, מריצים backtest גם לא ביום הקבוע

# --- נעילות (מזהה ייחודי לכל ג'וב) ---
LOCKS = dict(scan=434343, grade=454545, morning=424242, monitor=464646, report=474747)
