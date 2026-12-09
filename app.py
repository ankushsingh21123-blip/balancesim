"""BalanceSim: Monte Carlo balance and RTP simulator for game economies.

Give it a weighted payout table (symbols with weights and payouts), a spin cost
and a trial count, and it returns RTP, hit frequency, variance, a 95% interval,
per-symbol contribution and a payout histogram. It can also solve for the weight
that moves a table to a target RTP. Synthetic demo data only. AI-assisted project.
"""
import math
import random
from flask import Flask, jsonify, request, Response
from page import PAGE

MAX_TRIALS = 200000


def validate(payload):
    d = payload if isinstance(payload, dict) else {}
    syms = d.get("symbols")
    if not isinstance(syms, list) or not syms:
        return None, "symbols must be a non-empty list"
    if len(syms) > 20:
        return None, "at most 20 symbols"
    clean = []
    for s in syms:
        if not isinstance(s, dict):
            return None, "each symbol must be an object"
        name = str(s.get("name", "")).strip()
        w = s.get("weight")
        p = s.get("payout")
        if not name or len(name) > 24:
            return None, "symbol name is required (max 24 chars)"
        if not isinstance(w, (int, float)) or isinstance(w, bool) or w <= 0:
            return None, "weight must be a number > 0"
        if not isinstance(p, (int, float)) or isinstance(p, bool) or p < 0:
            return None, "payout must be a number >= 0"
        clean.append({"name": name, "weight": float(w), "payout": float(p)})
    cost = d.get("cost", 1)
    if not isinstance(cost, (int, float)) or isinstance(cost, bool) or cost <= 0:
        return None, "cost must be a number > 0"
    trials = d.get("trials", 20000)
    if not isinstance(trials, int) or isinstance(trials, bool) or not 100 <= trials <= MAX_TRIALS:
        return None, "trials must be a whole number between 100 and %d" % MAX_TRIALS
    seed = d.get("seed", 7)
    if not isinstance(seed, int) or isinstance(seed, bool):
        return None, "seed must be a whole number"
    return {"symbols": clean, "cost": float(cost), "trials": trials, "seed": seed}, None


def analytic(symbols, cost):
    total = sum(s["weight"] for s in symbols)
    ev = sum(s["weight"] * s["payout"] for s in symbols) / total
    return {"rtp": ev / cost,
            "hit_frequency": sum(s["weight"] for s in symbols if s["payout"] > 0) / total,
            "contribution": {s["name"]: (s["weight"] * s["payout"] / total) / cost for s in symbols}}


def simulate(symbols, cost, trials, seed):
    rng = random.Random(seed)
    names = [s["name"] for s in symbols]
    weights = [s["weight"] for s in symbols]
    payouts = [s["payout"] for s in symbols]
    counts = [0] * len(symbols)
    total_paid = 0.0
    wins = 0
    max_win = 0.0
    sum_sq = 0.0
    hist = {}
    for _ in range(trials):
        i = rng.choices(range(len(symbols)), weights=weights, k=1)[0]
        counts[i] += 1
        p = payouts[i]
        total_paid += p
        sum_sq += p * p
        if p > 0:
            wins += 1
        if p > max_win:
            max_win = p
        bucket = "%g" % p
        hist[bucket] = hist.get(bucket, 0) + 1
    mean = total_paid / trials
    var = max(sum_sq / trials - mean * mean, 0.0)
    sd = math.sqrt(var)
    half = 1.96 * sd / math.sqrt(trials)
    per = []
    for idx, s in enumerate(symbols):
        observed = counts[idx] / trials
        expected = s["weight"] / sum(weights)
        per.append({"name": s["name"], "payout": s["payout"],
                    "observed_share": round(observed, 5),
                    "expected_share": round(expected, 5),
                    "hits": counts[idx],
                    "rtp_contribution": round((s["weight"] * s["payout"] / sum(weights)) / cost, 5)})
    return {
        "trials": trials,
        "seed": seed,
        "rtp": round(mean / cost, 5),
        "rtp_ci95": [round((mean - half) / cost, 5), round((mean + half) / cost, 5)],
        "hit_frequency": round(wins / trials, 5),
        "mean_payout": round(mean, 5),
        "std_dev": round(sd, 5),
        "variance": round(var, 5),
        "max_win": round(max_win, 2),
        "payout_histogram": [{"payout": k, "count": hist[k]} for k in sorted(hist, key=float)],
        "symbols": per,
    }


def tune_weights(symbols, cost, target):
    total_w = sum(s["weight"] for s in symbols)
    highest = max(range(len(symbols)), key=lambda i: symbols[i]["payout"])
    others = total_w - symbols[highest]["weight"]
    max_payout = max(s["payout"] for s in symbols)
    # RTP is monotonic in the top payout weight: binary search it.
    lo, hi = 1e-6, 1e6
    best = None
    for _ in range(80):
        mid = (lo + hi) / 2
        trial = [dict(s) for s in symbols]
        trial[highest]["weight"] = mid
        rtp = analytic(trial, cost)["rtp"]
        best = (mid, rtp)
        if abs(rtp - target) < 1e-9:
            break
        if rtp > target:
            hi = mid
        else:
            lo = mid
    if best is None or abs(best[1] - target) > 0.002:
        return None, "target RTP is not reachable with this payout table"
    tuned = [{"name": s["name"], "weight": round(s["weight"], 6), "payout": s["payout"]} for s in symbols]
    tuned[highest]["weight"] = round(best[0], 6)
    return {"tuned_symbol": symbols[highest]["name"], "weights": tuned,
            "achieved_rtp": round(best[1], 5),
            "other_weight_total": round(others, 6),
            "max_payout": max_payout}, None


def create_app():
    app = Flask(__name__)

    def err(m, code=400):
        return jsonify({"error": m}), code

    @app.get("/")
    def index():
        return Response(PAGE, mimetype="text/html")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "balancesim"})

    @app.post("/api/simulate")
    def simulate_route():
        cfg, problem = validate(request.get_json(silent=True))
        if problem:
            return err(problem)
        out = simulate(cfg["symbols"], cfg["cost"], cfg["trials"], cfg["seed"])
        out["analytic"] = {k: (round(v, 5) if isinstance(v, float) else
                               {n: round(x, 5) for n, x in v.items()})
                           for k, v in analytic(cfg["symbols"], cfg["cost"]).items()}
        out["cost"] = cfg["cost"]
        return jsonify(out)

    @app.post("/api/tune")
    def tune_route():
        cfg, problem = validate(request.get_json(silent=True))
        if problem:
            return err(problem)
        target = (request.get_json(silent=True) or {}).get("target_rtp")
        if not isinstance(target, (int, float)) or isinstance(target, bool) or not 0 < target < 20:
            return err("target_rtp must be a number between 0 and 20")
        out, problem = tune_weights(cfg["symbols"], cfg["cost"], float(target))
        if problem:
            return err(problem, 422)
        return jsonify(out)

    return app


app = create_app()

if __name__ == "__main__":
    app.run()
