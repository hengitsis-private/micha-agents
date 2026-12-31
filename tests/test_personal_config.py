"""בדיקות: קונפיג רשימה אישית ב-Postgres — זרע, fallback, ולידציה, עריכת דשבורד."""
import pytest

from core import personal


class FakeCursor:
    """מדמה את טבלת personal_config בזיכרון, כולל ON CONFLICT DO NOTHING."""

    def __init__(self, store=None):
        self.store = {} if store is None else store
        self._result = []

    def execute(self, sql, params=None):
        params = list(params or [])
        if sql.startswith("INSERT INTO personal_config"):
            row = dict(zip(personal.COLUMNS, params))
            self.store.setdefault(row["ticker"], row)   # DO NOTHING על קונפליקט
            self._result = []
        elif sql.startswith("SELECT"):
            rows = [r for r in self.store.values() if r["active"]]
            rows.sort(key=lambda r: (r["sort_order"], r["ticker"]))
            self._result = [tuple(r[k] for k in personal.COLUMNS) for r in rows]
        elif sql.startswith("UPDATE personal_config"):
            ticker, values = params[-1], params[:-1]
            if ticker not in self.store:
                self._result = []
                return
            fields = [part.split(" = ")[0].strip('"')
                      for part in sql.split(" SET ")[1].split(", updated_at")[0].split(", ")]
            self.store[ticker].update(zip(fields, values))
            self._result = [tuple(self.store[ticker][k] for k in personal.COLUMNS)]
        else:
            raise AssertionError(f"SQL לא צפוי: {sql}")

    def fetchall(self):
        return self._result

    def fetchone(self):
        return self._result[0] if self._result else None


def test_seed_rows_held_and_corrections():
    rows = personal.seed_rows()
    assert len(rows) == 30
    held = [r["ticker"] for r in personal.order_rows(rows) if r["status"] == "held"]
    assert held == ["GOOGL", "AVGO", "NVDA", "ABT"]
    ibit = next(r for r in rows if r["ticker"] == "IBIT")
    assert ibit["status"] == "watching" and "31.12.2026" in ibit["note"]
    abt = next(r for r in rows if r["ticker"] == "ABT")
    assert abt["shares"] == 3 and abt["entry_price"] == 113.0
    assert abt["stop_price"] == 102.89 and abt["tp1"] == 119.06 and abt["tp2"] == 129.24


def test_seed_idempotent_and_never_overwrites_edits():
    cur = FakeCursor()
    personal.ensure_seeded(cur)
    assert len(cur.store) == 30
    personal.update(cur, "ABT", {"stop_price": 113.0, "note": "סטופ עלה לכניסה"})
    personal.ensure_seeded(cur)          # זריעה שנייה לא דורסת ולא משכפלת
    assert len(cur.store) == 30
    assert cur.store["ABT"]["stop_price"] == 113.0
    assert cur.store["ABT"]["note"] == "סטופ עלה לכניסה"


def test_fetch_and_held_ordering():
    cur = FakeCursor()
    personal.ensure_seeded(cur)
    rows = personal.order_rows(personal.fetch_rows(cur))
    assert [r["ticker"] for r in rows[:4]] == ["GOOGL", "AVGO", "NVDA", "ABT"]
    assert rows[4]["status"] == "watching"


def test_load_fallback_without_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    rows, source = personal.load()
    assert source == "config" and len(rows) == 30


def test_load_fallback_when_db_down(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://invalid")
    def boom():
        raise RuntimeError("db down")
    monkeypatch.setattr(personal.db, "tx", boom)
    rows, source = personal.load()
    assert source == "config" and len(rows) == 30


def test_load_from_db(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://fake")
    store = {}
    from contextlib import contextmanager
    @contextmanager
    def fake_tx():
        yield FakeCursor(store)
    monkeypatch.setattr(personal.db, "tx", fake_tx)
    rows, source = personal.load()
    assert source == "db" and len(rows) == 30 and len(store) == 30
    rows, source = personal.load()       # ריצה שנייה: זרע אידמפוטנטי
    assert source == "db" and len(store) == 30


def test_validate_update_cleans_and_rejects():
    clean = personal.validate_update(
        {"status": "held", "shares": "3", "entry_price": "113",
         "entry_date": "2026-12-30", "note": "  הערה  ", "tp1": ""})
    assert clean == {"status": "held", "shares": 3.0, "entry_price": 113.0,
                     "entry_date": "2026-12-30", "note": "הערה", "tp1": None}
    for bad in ({"status": "sold"}, {"shares": -1}, {"entry_price": "abc"},
                {"entry_date": "30.12.2026"}, {"tp1": 120, "tp2": 110},
                {"unknown": 1}, {}, {"note": "x" * 501}):
        with pytest.raises(ValueError):
            personal.validate_update(bad)


def test_update_unknown_ticker():
    cur = FakeCursor()
    personal.ensure_seeded(cur)
    with pytest.raises(LookupError):
        personal.update(cur, "ZZZZ", {"status": "held"})


def test_dashboard_edit_endpoint(monkeypatch):
    import dashboard.app as dash
    monkeypatch.setenv("DASHBOARD_TOKEN", "secret-test-token")
    monkeypatch.setenv("DATABASE_URL", "postgres://fake")
    saved = {}
    def fake_update(ticker, fields):
        saved.update(ticker=ticker, fields=fields)
        return {"ticker": ticker, **personal.validate_update(fields)}
    monkeypatch.setattr(dash.personal_config, "update_via_db", fake_update)
    dash.CACHE.update(at=0.0, payload={"rows": []})
    client = dash.app.test_client()
    client.post("/login", data={"token": "secret-test-token"},
                base_url="https://example.test")

    r = client.post("/api/personal/abt", json={"status": "held", "stop_price": 113},
                    base_url="https://example.test",
                    headers={"Origin": "https://example.test"})
    assert r.status_code == 200 and r.get_json()["row"]["stop_price"] == 113.0
    assert saved["ticker"] == "ABT" and dash.CACHE["payload"] is None

    # Origin זר נחסם, ולידציה נכשלת ב-400
    r = client.post("/api/personal/ABT", json={"status": "held"},
                    base_url="https://example.test",
                    headers={"Origin": "https://evil.test"})
    assert r.status_code == 403
    r = client.post("/api/personal/ABT", json={"status": "sold"},
                    base_url="https://example.test")
    assert r.status_code == 400


def test_dashboard_edit_disabled_without_database_url(monkeypatch):
    import dashboard.app as dash
    monkeypatch.delenv("DASHBOARD_TOKEN", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    client = dash.app.test_client()
    r = client.post("/api/personal/ABT", json={"status": "held"})
    assert r.status_code == 503 and "DATABASE_URL" in r.get_json()["error"]
    assert "עריכה מושבתת" in dash.PAGE   # ההודעה מוצגת גם בממשק
