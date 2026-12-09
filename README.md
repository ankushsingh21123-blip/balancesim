# BalanceSim

Monte Carlo balance simulator for weighted payout tables, built for a game-analyst role.

You describe a game's reward table (symbols with weights and payouts), a spin cost and a trial count. BalanceSim runs the simulation with a seeded RNG and reports RTP (return to player), hit frequency, variance and standard deviation, a 95% confidence interval on RTP, the maximum observed win, a payout histogram, and each symbol's observed vs expected share plus its share of RTP. A second endpoint solves for the weight that moves a table to a target RTP by binary search over the analytic formula.

Why the analytic and simulated numbers sit side by side: the closed-form RTP is `sum(weight_i * payout_i) / sum(weight_i) / cost`. The simulation should land inside the analytic 95% interval, which is exactly the check a balance designer runs before shipping a table.

## API

- `GET /api/health` - liveness plus service name.
- `POST /api/simulate` - body `{"symbols":[{"name","weight","payout"}], "cost":1, "trials":50000, "seed":7}`. Returns simulated RTP, analytic RTP, hit frequency, variance, std dev, RTP CI, max win, payout histogram and per-symbol stats.
- `POST /api/tune` - same body plus `"target_rtp":0.94`. Returns adjusted weights, the symbol it tuned, and the achieved RTP. Unreachable targets return 422.

## Run locally

```
pip install flask pytest
python -m pytest -q      # 8 tests
python app.py            # http://127.0.0.1:5000
```

## Notes

Pure standard library math (`random`, `math`) with no numpy or pandas. Flask API plus a single-page frontend served from `/`. Synthetic demo data only, no accounts, no tracking. AI-assisted project.
