import time, logging

def retry(fn, tries=3, base=2, what=""):
    """מריץ fn עד tries פעמים, עם המתנה הולכת וגדלה. כל כשל נרשם."""
    for i in range(1, tries + 1):
        try:
            return fn()
        except Exception:
            logging.getLogger("retry").warning(f"attempt {i}/{tries} failed: {what}", exc_info=True)
            if i == tries:
                raise
            time.sleep(base ** i)
