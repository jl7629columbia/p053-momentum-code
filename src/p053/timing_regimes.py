"""Shared functions for notebook 10 (J): post-2016 decay of momentum timing (D3) and performance by
market state (D4).

Inputs are the daily tables written by notebooks 2 and 3 (B2_strategies_daily.csv, C_skewt_daily.csv).
Every strategy return used here is the real-time one, r[t] = w[t-1] * WML[t], already stored in those tables.

Conventions
-----------
* "Timing gain" of a strategy = its Sharpe ratio minus the Sharpe ratio of real-time static WML
  (w_WML_realtime: constant exposure scaled to the market's volatility) over the same days.
* Market states are monthly. A month is a bear month when the DM2016 bear indicator is on at its first
  trading day (trailing two-year market return < 0, data through the previous day), so the state is known
  before the month starts. A bear month is a "rebound" when the market beats the risk-free rate that
  month and "bear, falling" otherwise. The rebound/falling split uses the same month's market return, so
  it describes when timing works; it is not a trading signal.
"""
import numpy as np
import pandas as pd

# =============================================================================
# Parameters
# =============================================================================

ANN_DAILY, ANN_MONTHLY = 252, 12
STRATS = ["WML", "BS2015", "cdVol", "DM2016", "skt_k_risk", "skt_mu_risk", "skt_risk_Ib"]
TIMING = STRATS[1:]  # Every rule except the static benchmark.
B2_STRATS = STRATS[:4]  # Stored in B2_strategies_daily.csv; the skew-t rules are in C_skewt_daily.csv.
STATES = ["Bull", "Bear, falling", "Rebound"]


# =============================================================================
# 1. Inputs
# =============================================================================


def load_inputs(b2_csv, c_csv, start="1935-01-01", *, full_weight_history=False):
    """Daily real-time returns and weights of the seven strategies, WML, market and bear indicator.

    Returns (returns, weights, market): returns and weights have one column per strategy; market has
    WML, mkt_excess, rf and Ib_bear. Rows start at `start` (the first day with real-time weights for every
    rule plus a buffer, as in notebooks 2 and 3). With full_weight_history, keep pre-sample
    closing weights so the first evaluation day can use the previous trading day's decision."""
    b2 = pd.read_csv(b2_csv, index_col=0, parse_dates=True)
    c = pd.read_csv(c_csv, index_col=0, parse_dates=True)
    if not b2.index.equals(c.index):
        raise ValueError("B2 and C tables cover different days")
    src = {s: (b2 if s in B2_STRATS else c) for s in STRATS}
    returns = pd.DataFrame({s: src[s][f"r_{s}_realtime"] for s in STRATS}).loc[start:]
    weights = pd.DataFrame({s: src[s][f"w_{s}_realtime"] for s in STRATS})
    if not full_weight_history:
        weights = weights.loc[start:]
    market = b2[["WML_ret", "mkt_excess", "rf", "Ib_bear"]].rename(columns={"WML_ret": "WML"}).loc[start:]
    if returns.isna().any().any():
        raise ValueError(f"Missing real-time returns after {start}")
    return returns, weights, market


# =============================================================================
# 2. Performance and inference
# =============================================================================


def sharpe(r, ann=ANN_DAILY):
    r = pd.Series(r).dropna()
    return r.mean() / r.std() * np.sqrt(ann)


def perf(r, ann=ANN_DAILY):
    """Annualized mean, volatility and Sharpe ratio, maximum drawdown (from an initial value of 1)."""
    r = r.dropna()
    nav = np.exp(np.log1p(r).cumsum())
    peak = np.maximum.accumulate(np.r_[1.0, nav.values])[1:]
    return pd.Series({"Ann. return %": r.mean() * ann * 100,
                      "Ann. volatility %": r.std() * np.sqrt(ann) * 100,
                      "Sharpe": r.mean() / r.std() * np.sqrt(ann),
                      "Max drawdown %": (1 - nav.values / peak).max() * 100,
                      "Years": len(r) / ann})


def gain_draws(r, bench, block=21, reps=2000, seed=0, ann=ANN_DAILY, batch=250):
    """Circular block bootstrap draws of Sharpe(r) - Sharpe(bench) on their common days.

    Same resampling scheme as strategy_core.block_bootstrap_sharpe_diff (blocks of `block` days, so
    volatility clustering and short-run autocorrelation are kept); returns the draws themselves so that two
    periods can be compared. Draws are made in batches to bound memory."""
    d = pd.concat([r, bench], axis=1).dropna().values
    n = len(d)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    out = []
    for b0 in range(0, reps, batch):
        m = min(batch, reps - b0)
        starts = rng.integers(0, n, size=(m, nb))
        idx = ((starts[:, :, None] + np.arange(block)) % n).reshape(m, -1)[:, :n]
        s = d[idx]  # m x n x 2
        sr = s.mean(1) / s.std(1, ddof=1) * np.sqrt(ann)
        out.append(sr[:, 0] - sr[:, 1])
    return np.concatenate(out)


def gain_change(r, bench, pre, post, block=21, reps=2000, seed=0, ann=ANN_DAILY):
    """Change in timing gain from period `pre` to period `post` (each a (start, end) pair).

    The two periods are resampled independently. Returns a Series with the gain in each period, the change
    (post - pre), its 95% percentile interval and a two-sided p-value for "no change" (draws centred on
    their mean, as in strategy_core)."""
    g = {}
    draws = {}
    for label, (a, z), sd in [("pre", pre, seed), ("post", post, seed + 1)]:
        x, b = r.loc[a:z], bench.loc[a:z]
        g[label] = sharpe(x, ann) - sharpe(b, ann)
        draws[label] = gain_draws(x, b, block, reps, sd, ann)
    est = g["post"] - g["pre"]
    dist = draws["post"] - draws["pre"]
    lo, hi = np.percentile(dist, [2.5, 97.5])
    p = (np.abs(dist - dist.mean()) >= abs(est) - 1e-15).mean()
    return pd.Series({"Gain before": g["pre"], "Gain after": g["post"], "Change": est,
                      "CI low": lo, "CI high": hi, "p-value": p})


def newey_west_t(x, lags=3):
    """t-statistic of the mean of x with Newey-West (Bartlett) standard errors."""
    x = pd.Series(x).dropna().values
    n = len(x)
    if n < 3:
        return np.nan
    e = x - x.mean()
    v = e @ e / n
    for k in range(1, min(lags, n - 1) + 1):
        v += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    return x.mean() / np.sqrt(v / n) if v > 0 else np.nan


def rolling_gain(returns, window=252 * 5, ann=ANN_DAILY):
    """Trailing `window`-day Sharpe ratio of each timing rule minus that of static WML."""
    roll = returns.rolling(window, min_periods=window)
    sr = roll.mean() / roll.std() * np.sqrt(ann)
    return sr[TIMING].sub(sr["WML"], axis=0)


def split_sweep(returns, years, end=None, ann=ANN_DAILY):
    """Timing gain after minus before a calendar split, for each split year in `years`."""
    rows = {}
    for y in years:
        before, after = returns.loc[:f"{y - 1}-12-31"], returns.loc[f"{y}-01-01":end]
        gb = before.apply(sharpe, ann=ann)
        ga = after.apply(sharpe, ann=ann)
        rows[y] = (ga[TIMING] - ga["WML"]) - (gb[TIMING] - gb["WML"])
    return pd.DataFrame(rows).T.rename_axis("first year after split")


# =============================================================================
# 3. Monthly series and market states
# =============================================================================


def compound(daily):
    """Compound daily simple returns into calendar-month returns (month-end index)."""
    return (1 + daily).groupby(daily.index.to_period("M")).prod(min_count=1).sub(1).to_timestamp("M")


def monthly_inputs(returns, weights, market):
    """Monthly returns, average prior-close weights held on return days, market return and bear flag."""
    monthly = compound(returns)
    total = compound(market["mkt_excess"] + market["rf"])
    rf = compound(market["rf"])
    month = market.index.to_period("M")
    m = pd.DataFrame({"mkt_excess": total - rf,
                      "bear": market["Ib_bear"].groupby(month).first().to_timestamp("M").astype(int)})
    held_weights = weights.shift(1).reindex(returns.index)
    avg_w = held_weights.groupby(held_weights.index.to_period("M")).mean().to_timestamp("M")
    return monthly, avg_w, m


def market_states(m):
    """Bull / Bear, falling / Rebound for each month (see the module docstring)."""
    s = pd.Series("Bull", index=m.index)
    s[(m["bear"] == 1) & (m["mkt_excess"] <= 0)] = "Bear, falling"
    s[(m["bear"] == 1) & (m["mkt_excess"] > 0)] = "Rebound"
    return s


def period_state_table(monthly, states, periods, strat="DM2016", ann=ANN_MONTHLY):
    """For each period and state: months, WML and `strat` mean return and Sharpe ratio, the mean monthly
    difference, and the state's share of the period's total difference (sum over months; shares add to
    100% within a period)."""
    def sr(r):
        sd = r.std()
        return r.mean() / sd * np.sqrt(ann) if len(r) > 1 and sd > 0 else np.nan

    rows = []
    for label, (a, z) in periods.items():
        x, s = monthly.loc[a:z], states.loc[a:z]
        total = (x[strat] - x["WML"]).sum()
        for st in STATES:
            y = x[s == st]
            d = y[strat] - y["WML"]
            rows.append({"Period": label, "State": st, "Months": len(y),
                         "WML %/month": y["WML"].mean() * 100, f"{strat} %/month": y[strat].mean() * 100,
                         "Difference %/month": d.mean() * 100,
                         "Share of period's difference %": d.sum() / total * 100,
                         "WML Sharpe": sr(y["WML"]), f"{strat} Sharpe": sr(y[strat])})
    return pd.DataFrame(rows).set_index(["Period", "State"])


def state_table(monthly, avg_w, states, ann=ANN_MONTHLY, lags=3):
    """Per strategy and state: months, mean monthly return, Sharpe, share of positive months, worst month,
    average position, and the mean difference from static WML with its Newey-West t-statistic."""
    rows = []
    for st in STATES:
        idx = states.index[states == st]
        for s in STRATS:
            r = monthly.loc[idx, s]
            d = r - monthly.loc[idx, "WML"]
            rows.append({"State": st, "Strategy": s, "Months": len(r),
                         "Mean %/month": r.mean() * 100,
                         "Sharpe (ann.)": r.mean() / r.std() * np.sqrt(ann) if len(r) > 1 else np.nan,
                         "Positive months %": (r > 0).mean() * 100,
                         "Worst month %": r.min() * 100,
                         "Avg. held position": avg_w.loc[idx, s].mean(),
                         "vs WML %/month": d.mean() * 100,
                         "t vs WML (NW)": newey_west_t(d, lags) if s != "WML" else np.nan})
    return pd.DataFrame(rows).set_index(["State", "Strategy"])
