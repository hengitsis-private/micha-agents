"""בדיקות בסיס על נתונים סינתטיים. הרצה: pytest"""
import numpy as np, pandas as pd
from strategy.indicators import prepare
from strategy.exits import build_plan, simulate, with_plan
from strategy.grading import grade
from strategy import backtest, paper, trend_template as tt

def make(prices):
    p = np.array(prices, dtype=float)
    idx = pd.bdate_range("2022-01-03", periods=len(p))
    return pd.DataFrame({"Open": p, "High": p * 1.01, "Low": p * 0.99, "Close": p,
                         "Volume": 1_000_000}, index=idx)

def plan(**kw):
    base = dict(i=0, type="תיקון", entry_type="pullback", entry=100.0, stop=95.0, structural_stop=95.0,
                tp1=110.0, tp2=120.0, signals=["ממוצע 20"], atr=2.0, ma150=90.0, vol_ratio=1.0)
    return {**base, **kw}

def test_stop_hit_is_minus_one_r():
    d, _, _ = prepare(make([100, 95.5] + [94] * 40))
    assert simulate(d, plan(), "classic") == -1.0

def test_gap_below_stop_exits_at_open():
    d, _, _ = prepare(make([100] + [94] * 40))
    assert abs(simulate(d, plan(), "classic") + 1.2) < 1e-9

def test_breakout_gap_enters_at_open():
    d, _, _ = prepare(make([99, 104] + [104] * 5 + [90] * 40))
    r = simulate(d, plan(entry_type="breakout"), "classic")
    assert abs(r - (90 - 104) / (104 - 95)) < 1e-9

def test_both_targets_hit():
    d, _, _ = prepare(make([100, 105, 111, 115, 121] + [121] * 40))
    r = simulate(d, plan(), "classic")
    assert r > 2.0                                # חצי ביעד 1 (2R) + חצי ביעד 2 (4R) = 3R

def test_breakout_without_trigger_is_skipped():
    d, _, _ = prepare(make([100] + [98] * 40))
    assert simulate(d, plan(entry_type="breakout"), "classic") is None

def test_high_risk_downgrades():
    assert grade(plan(stop=88.0, tp1=130.0))["letter"] != "A"

def test_trend_conditions():
    assert tt.check(make(np.linspace(50, 150, 300))) is None
    assert tt.check(make(np.linspace(150, 50, 300))) == "tt1_above_150_200"

def test_scanner_and_backtest_share_conditions():
    rng = np.random.default_rng(1)
    df = make(50 * np.exp(np.cumsum(rng.normal(0.001, 0.015, 500))))
    daily = tt.passes(df)
    for n in range(260, 500, 20):                 # אין מבט לעתיד: אותה תשובה גם על נתונים חתוכים
        assert (tt.check(df.iloc[:n]) is None) == bool(daily.iloc[n - 1])

def test_market_filter_keeps_only_up_market_trades():
    k = {("half", "דגל", m): [(1.0, True, False)] * 40 + [(-1.0, False, False)] * 40 for m in backtest.METHODS}
    assert backtest.judge(k, {}, "דגל")["avg_r"] == 0.0
    j = backtest.judge(k, {}, "דגל", only_up=True)
    assert j["n"] == 40 and j["avg_r"] == 1.0

def _plan_at(base_low):
    d, _, _ = prepare(make([100] * 60))           # סטופ תנודתיות: 99 - 2*2 = 95
    return build_plan(d, 59, "תיקון", "pullback", 100.0, base_low, ["x"])

def test_nearest_stop_is_used():
    assert abs(_plan_at(90.0)["stop"] - 95.0) < 1e-6      # המבני רחוק, נבחר התנודתיות
    assert _plan_at(97.0)["stop"] == 97.0                 # המבני קרוב יותר

def test_far_stop_means_no_setup():
    d, _, _ = prepare(make([100] * 60)); d["hl22"] = 10.0
    assert build_plan(d, 59, "תיקון", "pullback", 100.0, 85.0, ["x"]) is None

def test_paper_trade_profit():
    c = plan(letter="A")
    q = lambda x: dict(last=x, high=x, low=x)
    p = paper.update(None, "waiting", dict(status="in_position"), c, q(100.0), "2026-01-05")
    p = paper.update(p, "in_position", dict(status="tp1"), c, q(110.0), "2026-01-07")
    assert abs(paper.pnl(p, 110.0) - p["usd"] * 0.10) < 1e-6
    p = paper.update(p, "tp1", dict(status="closed", result="tp2", stop=100.0), c, q(120.0), "2026-01-09")
    assert p["status"] == "closed" and abs(paper.pnl(p) - p["usd"] * 0.15) < 1e-6   # חצי ב-10%, חצי ב-20%

def test_pool_decides_and_own_history_only_nudges():
    k = lambda rs: {("half", "דגל", m): [(r, True, False) for r in rs] for m in backtest.METHODS}
    good, bad = [1.0, 1.0, -0.5] * 20, [-1.0] * 12
    j = backtest.judge(k(good), k(bad), "דגל")
    assert j["verdict"] == "מאושר" and j["bonus"] < 0
    assert backtest.judge(k(good[:9]), {}, "דגל")["verdict"] == "אין מספיק מידע"
    assert backtest.judge(k([-1.0] * 40), k(good), "דגל")["verdict"] == "נדחה"

def test_exit_plans_move_targets():
    d, _, _ = prepare(make([100] * 60))
    s = build_plan(d, 59, "דגל", "breakout", 100.0, 95.0, ["דגל"], height=10.0)
    assert (s["tp1"], s["tp2"]) == (105.0, 110.0)
    f = with_plan(s, "full_20")
    assert (f["tp1"], f["tp2"], f["time_stop"], f["stop"]) == (110.0, 120.0, 20, s["stop"])
    assert grade(with_plan(s, "half_rr2"))["rr"] == 2.0 and grade(s)["rr"] == 1.0

def test_compare_requires_beating_random_entry():
    rng = np.random.default_rng(0)
    t = lambda mean, n: [(x, True, i % 2 == 0) for i, x in enumerate(rng.normal(mean, 1, n))]
    pool = {("full", "דגל", "classic"): t(0.3, 400), ("full", "דגל", "control"): t(0.3, 1200)}
    assert not backtest.compare(pool, "full", "דגל")["passed"]      # רווחי, אבל לא יותר מאקראי
    pool[("full", "דגל", "control")] = t(0.0, 1200)
    assert backtest.compare(pool, "full", "דגל")["passed"]

def test_stop_inside_daily_noise_is_ignored():
    assert abs(_plan_at(99.5)["stop"] - 95.0) < 1e-6      # חצי דולר, כשהתנודה היומית היא 2
