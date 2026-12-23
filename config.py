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
MAX_RISK_PCT = 8.0                # סטופ רחוק מזה = אין סטאפ
MIN_RR_TARGET = 2.0               # יעד ברירת מחדל ביחידות סיכון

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

# --- נעילות (מזהה ייחודי לכל ג'וב) ---
LOCKS = dict(scan=434343, grade=454545, morning=424242, monitor=464646, report=474747)
