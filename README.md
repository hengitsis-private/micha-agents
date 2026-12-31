# Micha Agents

מערכת סריקה וניתוח טכני למניות אמריקאיות, לפי שיטת מיכו (ממוצעי 150/200),
ארבעה תנאי מגמה מתוך ה-Trend Template של Minervini, ותבניות וסטופים בהשראת Bulkowski.
כלי עזר לניתוח בלבד, לא ייעוץ השקעות.

## הזרימה היומית
1. scan (אחרי הסגירה): מסנן מניות לטבלת watchlist.
2. grade (שעה אחרי): סטאפ ודרגה לכל מניה. ה-backtest המלא רץ פעם בשבוע (שישי)
   ונשמר במטמון; הפסיקה ייעוצית ומוצגת ליד הסטאפ, לא מסתירה סטאפ A/B.
   דרגה C מופיעה בסיכום היומי. הרשימה האישית מוערכת תמיד, בלי שערי גילוי.
3. morning (לפני הפתיחה): סיכום לטלגרם, כולל מצב הרשימה האישית.
4. monitor (כל 10 דקות): התראות על כניסה, יעדים, סטופ וסיום, ורישום עסקה וירטואלית.
5. report (אחרי הסגירה): רווח והפסד של העסקאות הווירטואליות.
6. dashboard (תמיד דלוק): רשימת המעקב האישית עם מחיר חי וגרדיאנט צבעים.

## רשימת מעקב אישית
30 מניות (תקרה 50): מוחזקות GOOGL, AVGO, NVDA, ABT;
מעקב IBIT, PANW, ZS, OKTA, XOM, COP, LNG, WMB, CRM, NOW, RBRK, KO, PG, AMZN, MCD,
LLY, NVO, V, BRK.B (בקוד BRK-B), RTX, UNP, DIS, PGR, CB, ISRG, VZ.
המקור האמיתי הוא טבלת `personal_config` ב-Postgres: סטטוס, הערות ושדות
פוזיציה (כמות, מחיר ותאריך כניסה, סטופ, יעד 1, יעד 2, תוכנית) נערכים
מהדשבורד בלי שינוי קוד. `PERSONAL_WATCHLIST` ב-config.py הוא הזרע הראשוני
(נטען אוטומטית לטבלה ריקה, בלי לדרוס עריכות) ו-fallback כשאין `DATABASE_URL`
או ה-DB לא זמין. הוספת שם חדש עדיין דורשת שורת זרע בקונפיג.
לכל מניה תיאור עברי קצר שמוצג בדשבורד. כל אחת מופיעה בדוחות ובדשבורד
עם מצב: מוחזקת / מתבשל / טריגר / אזהרה / מעקב, מרחק מממוצע 150 ו-ATR.
סטאפים: תיקון, דגל, ספל וידית, בסיס שטוח, ונגיעה בממוצע 150 (שיטת מיכו,
עם מצב מתבשל בתוך ATR אחד מהממוצע וטריגר חזרה מעל שיא אתמול).

## ניהול סטאפ רב-יומי
סטופ רק עולה, אף פעם לא יורד. אחרי יעד 1 מממשים חצי, הסטופ עולה למחיר הכניסה
והיתרה נגררת למעלה (Bulkowski). היעדים קבועים ממדידת התבנית; לא מזיזים יעד
כי המחיר מתקרב אליו. תבנית חדשה גבוהה יותר היא סטאפ חדש עם יעד חדש.
עצירת זמן: 10 ימי מסחר בלי יעד 1 ויוצאים.

## דשבורד
מקומי: `python -m dashboard.app` ואז http://localhost:8080
רענון אוטומטי כל 5 דקות וכפתור "רענון עכשיו" למחירים מיידיים.
צבע: אדום רחוק מתחת לכניסה/בהפסד, כתום-צהוב בכניסה, ירוק מתחזק לקראת היעדים.
מחיר תוך-יומי מ-Alpaca IEX אם מוגדרים מפתחות, אחרת yfinance (פיד חלקי).
אופציונלי: `DASHBOARD_TOKEN` מציג בעלייה מסך כניסה עם שדה טוקן; אחרי אימות
נשמר cookie חתום (HttpOnly) ל-30 יום, ויש כפתור יציאה. נתמכים גם
`?token=...` בכתובת וכותרת `X-Dashboard-Token`.
עריכת סטטוס ופוזיציה בכל כרטיס ("עריכת סטטוס ופוזיציה") נשמרת ל-Postgres
דרך `POST /api/personal/<ticker>` מאחורי אותו אימות, עם בדיקת Origin.
בלי `DATABASE_URL` לדשבורד העריכה מושבתת והרשימה נקראת מ-config.py.

## איפה לשנות מה
- מספרים וספים: config.py
- כללי סטאפ: strategy/setups.py, strategy/patterns.py
- סטופים ויעדים: strategy/exits.py (משפיע גם על ה-backtest וגם על המעקב)
- תנאי המגמה: strategy/trend_template.py (חל על הסורק ועל ה-backtest)
- תוכניות יציאה: EXIT_PLANS ו-EXIT_PLAN ב-config.py
- פילטר S&P: MARKET_FILTER ב-config.py
- ציון: strategy/grading.py
- סכום לעסקה וירטואלית: PAPER_USD ב-config.py, החישוב ב-strategy/paper.py

## הרצה מקומית
pip install -r requirements.txt
export DATABASE_URL=... TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=...
python -m jobs.scan
python -m jobs.grade
python -m jobs.morning
pytest

## Railway
חמישה שירותי cron מאותו ריפו + Postgres:
- python -m jobs.scan     0 22 * * 1-5
- python -m jobs.grade    0 23 * * 1-5
- python -m jobs.morning  0 13 * * 1-5
- python -m jobs.monitor  */10 13-21 * * 1-5
- python -m jobs.report   30 21 * * 1-5
משתנים משותפים: DATABASE_URL, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, ALPACA_KEY ו-ALPACA_SECRET (אופציונלי).

דשבורד: שירות חדש ונפרד מאותו ריפו, בלי לגעת בשירותי ה-cron:
1. New Service -> GitHub Repo -> micha-agents.
2. Settings -> Config-as-code path: `dashboard/railway.toml`.
3. Variables: ALPACA_KEY, ALPACA_SECRET (אופציונלי), DASHBOARD_TOKEN (מומלץ),
   ו-DATABASE_URL כמשתנה Reference לשירות ה-Postgres של הפרויקט
   (Variables -> New Variable -> Add Reference -> Postgres -> DATABASE_URL).
   בלי זה הדשבורד עובד ב-fallback מ-config.py והעריכה מושבתת.
4. Networking -> Generate Domain: כתובת חינמית `*.up.railway.app`.
עלות משוערת: שירות קטן תמיד דלוק, בערך $2.5–5 לחודש לפי שימוש.
