import pytest
from app import create_app

TABLE = {"symbols": [{"name": "Cherry", "weight": 45, "payout": 0},
                     {"name": "Lemon", "weight": 25, "payout": 0.2},
                     {"name": "Bell", "weight": 18, "payout": 1},
                     {"name": "Seven", "weight": 10, "payout": 3},
                     {"name": "Jackpot", "weight": 2, "payout": 15}],
         "cost": 1, "trials": 20000, "seed": 11}


@pytest.fixture
def c():
    return create_app().test_client()


def post(c, path, payload):
    return c.post(path, json=payload)


def test_health_and_page(c):
    assert c.get("/api/health").json["service"] == "balancesim"
    assert b"BalanceSim" in c.get("/").data


def test_same_seed_is_reproducible(c):
    a = post(c, "/api/simulate", TABLE).json
    b = post(c, "/api/simulate", TABLE).json
    assert a["rtp"] == b["rtp"] and a["max_win"] == b["max_win"]
    other = post(c, "/api/simulate", dict(TABLE, seed=99)).json
    assert other["rtp"] != a["rtp"]


def test_analytic_rtp_formula(c):
    d = post(c, "/api/simulate", TABLE).json
    expected = (45 * 0 + 25 * 0.2 + 18 * 1 + 10 * 3 + 2 * 15) / 100
    assert d["analytic"]["rtp"] == pytest.approx(expected, abs=1e-4)
    assert d["analytic"]["hit_frequency"] == pytest.approx(0.55, abs=1e-6)


def test_simulated_rtp_lands_in_interval(c):
    d = post(c, "/api/simulate", TABLE).json
    lo, hi = d["rtp_ci95"]
    assert lo <= d["analytic"]["rtp"] <= hi
    assert sum(s["hits"] for s in d["symbols"]) == 20000
    assert sum(s["observed_share"] for s in d["symbols"]) == pytest.approx(1.0, abs=1e-4)


def test_histogram_and_contributions(c):
    d = post(c, "/api/simulate", TABLE).json
    assert sum(h["count"] for h in d["payout_histogram"]) == 20000
    total = sum(s["rtp_contribution"] for s in d["symbols"])
    assert total == pytest.approx(d["analytic"]["rtp"], abs=1e-3)


def test_validation(c):
    assert post(c, "/api/simulate", {}).status_code == 400
    assert post(c, "/api/simulate", dict(TABLE, symbols=[])).status_code == 400
    assert post(c, "/api/simulate", {"symbols": [{"name": "x", "weight": 0, "payout": 1}]}).status_code == 400
    assert post(c, "/api/simulate", dict(TABLE, trials=5)).status_code == 400
    assert post(c, "/api/simulate", dict(TABLE, cost=-1)).status_code == 400


def test_tune_reaches_target(c):
    d = post(c, "/api/tune", dict(TABLE, target_rtp=0.94)).json
    assert d["achieved_rtp"] == pytest.approx(0.94, abs=0.003)
    assert d["tuned_symbol"] == "Jackpot"
    tuned = dict(TABLE, symbols=d["weights"], trials=20000)
    sim = post(c, "/api/simulate", tuned).json
    assert sim["analytic"]["rtp"] == pytest.approx(0.94, abs=0.003)


def test_tune_rejects_unreachable_target(c):
    assert post(c, "/api/tune", dict(TABLE, target_rtp=0.01)).status_code == 422
    assert post(c, "/api/tune", dict(TABLE, target_rtp=0)).status_code == 400
