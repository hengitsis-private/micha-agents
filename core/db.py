"""גישה ל-Postgres: חיבור, יצירת טבלאות, נעילה מפני ריצות חופפות."""
import os, sys, json
from contextlib import contextmanager
import psycopg2

SCHEMA = """
CREATE TABLE IF NOT EXISTS watchlist (
  ticker TEXT PRIMARY KEY, data JSONB, run_id TEXT, created_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE IF NOT EXISTS trade_candidates (
  ticker TEXT PRIMARY KEY, data JSONB, run_id TEXT, created_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE IF NOT EXISTS monitor_state (
  ticker TEXT PRIMARY KEY, state JSONB, updated_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE IF NOT EXISTS personal_watchlist (
  ticker TEXT PRIMARY KEY, data JSONB, run_id TEXT, created_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE IF NOT EXISTS personal_config (
  ticker TEXT PRIMARY KEY, status TEXT NOT NULL DEFAULT 'watching',
  sector TEXT DEFAULT '', "desc" TEXT DEFAULT '', note TEXT DEFAULT '',
  display TEXT, sort_order INT DEFAULT 0, active BOOLEAN DEFAULT TRUE,
  shares NUMERIC, entry_price NUMERIC, entry_date DATE,
  stop_price NUMERIC, tp1 NUMERIC, tp2 NUMERIC, plan_note TEXT DEFAULT '',
  updated_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE IF NOT EXISTS bt_cache (
  id INT PRIMARY KEY, data JSONB, updated_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE IF NOT EXISTS paper_trades (
  id TEXT PRIMARY KEY, ticker TEXT, status TEXT, opened DATE, closed DATE,
  usd NUMERIC, realized NUMERIC, data JSONB, updated_at TIMESTAMPTZ DEFAULT now());
"""

def connect():
    return psycopg2.connect(os.environ["DATABASE_URL"])

@contextmanager
def tx():
    """טרנזקציה אחת: הכל נכתב, או שכלום לא נכתב."""
    conn = connect()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(SCHEMA)
            yield cur
    finally:
        conn.close()

def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, default=float)

class RunLock:
    """נעילת Postgres. ריצה שמוצאת נעילה פעילה יוצאת בשקט."""
    def __init__(self, lock_id, log):
        self.lock_id, self.log = lock_id, log
    def __enter__(self):
        self.conn = connect()
        cur = self.conn.cursor()
        cur.execute("SELECT pg_try_advisory_lock(%s)", (self.lock_id,))
        if not cur.fetchone()[0]:
            self.log.warn("another run is active, exiting")
            self.conn.close(); sys.exit(0)
        return self
    def __exit__(self, *exc):
        self.conn.close()             # סגירת החיבור משחררת את הנעילה
