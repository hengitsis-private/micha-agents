"""לוגים בפורמט JSON. כל שורה נושאת run_id ושם הג'וב."""
import json, logging, sys, traceback, uuid
from datetime import datetime, timezone

RUN_ID = uuid.uuid4().hex[:8]

class _Json(logging.Formatter):
    def format(self, r):
        d = {"ts": datetime.now(timezone.utc).isoformat(), "level": r.levelname,
             "run_id": RUN_ID, "job": r.name, "msg": r.getMessage()}
        d.update(getattr(r, "fields", {}))
        if r.exc_info:
            d["traceback"] = "".join(traceback.format_exception(*r.exc_info))
        return json.dumps(d, ensure_ascii=False, default=str)

class Logger:
    def __init__(self, job):
        self._l = logging.getLogger(job)
        if not self._l.handlers:
            h = logging.StreamHandler(sys.stdout); h.setFormatter(_Json())
            self._l.addHandler(h); self._l.setLevel(logging.INFO)
    def info(self, msg, **f):  self._l.info(msg, extra={"fields": f})
    def warn(self, msg, **f):  self._l.warning(msg, extra={"fields": f})
    def error(self, msg, **f): self._l.error(msg, exc_info=True, extra={"fields": f})
