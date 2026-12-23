import os, requests
from core.utils import retry

MAX_LEN = 4000                        # מגבלת אורך הודעה בטלגרם

def telegram(text, log=None):
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat:
        if log: log.warn("telegram not configured")
        return
    for i in range(0, len(text), MAX_LEN):          # הודעות ארוכות נשלחות בחלקים
        chunk = text[i:i + MAX_LEN]
        retry(lambda: requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
              json={"chat_id": chat, "text": chunk}, timeout=10).raise_for_status(), what="telegram")
