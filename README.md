# Micha Agents

מערכת סריקה וניתוח טכני למניות אמריקאיות, לפי שיטת מיכו (ממוצעי 150/200),
ארבעה תנאי מגמה מתוך ה-Trend Template של Minervini, ותבניות וסטופים בהשראת Bulkowski.
כלי עזר לניתוח בלבד, לא ייעוץ השקעות.

## הזרימה היומית
1. scan (אחרי הסגירה): מסנן מניות לטבלת watchlist.
2. grade (שעה אחרי): סטאפ, דרגה ו-backtest לכל סוג סטאפ על 100 מניות מהמדד. המאושרים ל-trade_candidates.
3. morning (לפני הפתיחה): סיכום לטלגרם.
4. monitor (כל 10 דקות): התראות על כניסה, יעדים, סטופ וסיום, ורישום עסקה וירטואלית.
5. report (אחרי הסגירה): רווח והפסד של העסקאות הווירטואליות.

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
