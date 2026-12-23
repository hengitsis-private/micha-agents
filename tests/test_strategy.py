"""בדיקות בסיס על נתונים סינתטיים. הרצה: pytest"""
import numpy as np, pandas as pd
from strategy.indicators import prepare
from strategy.exits import simulate
from strategy.grading import grade
from strategy import trend_template as tt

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
    d, _, _ = prepare(make([100] + [94] * 40))
    assert simulate(d, plan(), "classic") == -1.0

def test_both_targets_hit():
    d, _, _ = prepare(make([100, 105, 111, 115, 121] + [121] * 40))
    r = simulate(d, plan(), "classic")
    assert r > 2.0                                # חצי ביעד 1 (2R) + חצי ביעד 2 (4R) = 3R

def test_breakout_without_trigger_is_skipped():
    d, _, _ = prepare(make([100] + [98] * 40))
    assert simulate(d, plan(entry_type="breakout"), "classic") is None

def test_high_risk_downgrades():
    assert grade(plan(stop=88.0, tp1=130.0))["letter"] != "A"

def test_steady_uptrend_passes_template_except_rs():
    df = make(np.linspace(50, 150, 300))
    assert tt.check(df, rs_pct=90) is None
    assert tt.check(df, rs_pct=10) == "tt8_rs"
