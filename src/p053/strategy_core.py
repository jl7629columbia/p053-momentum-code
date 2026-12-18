"""Shared strategy functions for notebooks 2, 4 and 5.

Signal construction and scaling are line-for-line copies of the functions defined in
2_strategies.ipynb (themselves translations of the authors' ecoEvalDaily.m / ecoEvalMonthly.m).
test_strategies.py checks that this module reproduces the saved notebook-2 weights and that
every real-time quantity uses only information available at the time (no look-ahead).

Conventions
-----------
* A weight w[t] is decided at the close of day (month) t and multiplies the WML return of t+1.
* "Real-time" scaling uses expanding-window statistics through t only and clips weights to
  [w_min, w_max].
"""
import numpy as np
import pandas as pd

ANN_DAILY = 252
STRATS = ["WML", "BS2015", "cdVol", "DM2016"]


# ---------------------------------------------------------------------------
# Signals (copied from 2_strategies.ipynb)
# ---------------------------------------------------------------------------
def expanding_ols_forecast(x_all, WML, i0):
    """Expanding-window OLS WML[s+1] ~ 1 + x[s]; forecast t+1 with data through t.
    The slope is set to zero while all early x values are zero (MATLAB backslash behaviour)."""
    T = len(WML)
    x, y = x_all[:-1], WML[1:]
    ok = ~np.isnan(x)
    cs = lambda z: np.cumsum(np.where(ok, z, 0.0))
    n, sx, sy, sxx, sxy = np.cumsum(ok), cs(x), cs(y), cs(x * x), cs(x * y)
    mu = np.full(T, np.nan)
    for j in range(max(i0, 1), T):
        k = j - 1
        den = n[k] * sxx[k] - sx[k] ** 2
        b1 = (n[k] * sxy[k] - sx[k] * sy[k]) / den if abs(den) > 1e-30 else 0.0
        mu[j] = (sy[k] - b1 * sx[k]) / n[k] + b1 * x_all[j - 1]
    return mu


def daily_realized(df, win=126):
    """Rolling realized measures over `win` days using observations through the previous day
    (authors: win = 126, scaled to monthly units by win / 21)."""
    MKT = df["mkt"].values + df["rfr"].values
    mkt_log = np.log(1 + MKT + df["rfr"].values)   # authors' formula (adds rfr twice; effect is small)
    wml_log = np.log1p(df["WML"].values)
    roll = lambda x: pd.Series(x).rolling(win).sum().shift(1).values / (win / 21)
    return pd.DataFrame({"rvwml": roll(wml_log ** 2),
                         "dvwml": roll(np.minimum(wml_log, 0) ** 2),
                         "rvmkt": roll(mkt_log ** 2)}, index=df.index)


def signals_daily(df, start_year=1930, var_win=126, bear_win=504):
    """Unscaled daily weights for WML, BS2015, cdVol and DM2016, plus the bear-market indicator.
    df needs columns WML (simple return), mkt (market excess return), rfr (risk-free rate).
    Defaults are the authors' choices: 126-day variance window, 504-day (two-year) bear-market lookback."""
    WML = df["WML"].values
    T = len(WML)
    MKT = df["mkt"].values + df["rfr"].values
    rv = daily_realized(df, var_win)
    c2 = pd.Series(np.log1p(MKT)).rolling(bear_win).sum().shift(1).values
    Ib = np.zeros(T)
    Ib[bear_win:] = np.expm1(c2[bear_win:]) < 0     # bear market: trailing market return < 0
    i0 = np.argmax(df.index.year >= start_year) - 1
    mu = expanding_ols_forecast(Ib * rv["rvmkt"].values, WML, i0)
    with np.errstate(divide="ignore", invalid="ignore"):     # zero variance only in warm-up days, never evaluated
        W = pd.DataFrame({"WML": 1.0,
                          "BS2015": 1 / np.sqrt(rv["rvwml"].values),
                          "cdVol": 1 / np.sqrt(rv["dvwml"].values),
                          "DM2016": mu / rv["rvwml"].values}, index=df.index)
    return W, pd.Series(Ib, index=df.index, name="Ib")


def scale_author(W, WML, target):
    """Authors' full-sample scaling (uses future data; for replication only)."""
    MP = W.shift(1).mul(WML, axis=0)
    k = target.std() / MP.std()
    return W * k, k


def scale_realtime(W, WML, target, min_hist=252 * 5, w_min=-2.0, w_max=4.0):
    """Expanding-window scaling: row t uses data through t only; weights clipped to [w_min, w_max]."""
    MP = W.shift(1).mul(WML, axis=0)
    k = target.expanding(min_periods=min_hist).std().values[:, None] / MP.expanding(min_periods=min_hist).std()
    return (W * k).clip(w_min, w_max), k


def strat_returns(w, WML):
    return w.shift(1).mul(WML, axis=0)


# ---------------------------------------------------------------------------
# Performance
# ---------------------------------------------------------------------------
def sharpe(r, ann=ANN_DAILY):
    r = r.dropna()
    return r.mean() / r.std() * np.sqrt(ann)


def perf(r, ann=ANN_DAILY):
    r = r.dropna()
    cum = np.log1p(r).cumsum()
    return pd.Series({"Ann. return %": r.mean() * ann * 100,
                      "Ann. volatility %": r.std() * np.sqrt(ann) * 100,
                      "Sharpe": r.mean() / r.std() * np.sqrt(ann),
                      "Max drawdown %": (1 - np.exp(-(cum.cummax() - cum).max())) * 100,
                      "Worst day %": r.min() * 100,
                      "Skewness": r.skew()})


# ---------------------------------------------------------------------------
# Transaction costs
# ---------------------------------------------------------------------------
def net_paper(w, r, c):
    """Authors' convention (tc_analysis.py): (1 + w[t-1] r[t]) (1 - c |w[t] - w[t-1]|) - 1."""
    wl = w.shift(1)
    return (1 + wl * r) * (1 - c * (w - wl).abs()) - 1


def net_full(w, r, c, uto):
    """Full convention: c per dollar traded. Changing the WML position by dw trades |dw| in both legs
    (2|dw|); the monthly re-sort of the momentum portfolio trades |w| * (turnover_WIN + turnover_LOS),
    charged on the last trading day of the formation month (uto)."""
    wl = w.shift(1)
    cost = c * (2 * (w - wl).abs() + w.abs() * uto)
    return (1 + wl * r) * (1 - cost) - 1


def borrow_cost(w, fee_long_leg_short, fee_short_leg=None, ann=ANN_DAILY):
    """Daily stock-borrow cost of a WML position w (decided at t-1, held over t).
    A positive w shorts the loser leg, a negative w shorts the winner leg; the short notional is |w|.
    Fees are annual rates (scalars or Series aligned with w): fee_long_leg_short applies when shorting losers,
    fee_short_leg (default: same) when shorting winners."""
    fee_short_leg = fee_long_leg_short if fee_short_leg is None else fee_short_leg
    wl = w.shift(1)
    fl = np.asarray(fee_long_leg_short, float)
    fs = np.asarray(fee_short_leg, float)
    fee = np.where(wl.values >= 0, fl, fs)
    return pd.Series(fee / ann * wl.abs().values, index=w.index)


# ---------------------------------------------------------------------------
# Hedging
# ---------------------------------------------------------------------------
def rolling_beta(y, X, win=126, min_frac=0.8):
    """Rolling OLS y ~ 1 + X estimated on days t-win .. t-1 only (never day t).
    Returns a DataFrame of [alpha, betas] indexed like X."""
    Z = np.column_stack([np.ones(len(X)), X.values])
    yv = np.asarray(y, float)
    k = Z.shape[1]
    ok = ~(np.isnan(Z).any(1) | np.isnan(yv))
    Zc = np.where(ok[:, None], Z, 0.0)
    yc = np.where(ok, yv, 0.0)
    cZZ = np.cumsum(np.einsum("ti,tj->tij", Zc, Zc), 0)
    cZy = np.cumsum(Zc * yc[:, None], 0)
    cn = np.cumsum(ok)
    B = np.full((len(yv), k), np.nan)
    for t in range(win + 1, len(yv)):
        A_ = cZZ[t - 1] - cZZ[t - 1 - win]
        b_ = cZy[t - 1] - cZy[t - 1 - win]
        if cn[t - 1] - cn[t - 1 - win] >= win * min_frac:
            B[t] = np.linalg.solve(A_ + 1e-12 * np.eye(k), b_)
    return pd.DataFrame(B, index=X.index, columns=["alpha"] + list(X.columns))


def hedge(y, X, win=126):
    """Hedged return y[t] - beta[t] . X[t], with beta[t] estimated through t-1."""
    B = rolling_beta(y, X, win)
    return y - (B[list(X.columns)].values * X.values).sum(1), B


# ---------------------------------------------------------------------------
# Inference
# ---------------------------------------------------------------------------
def block_bootstrap_sharpe_diff(r1, r2, block=21, reps=2000, seed=0, ann=ANN_DAILY, batch=250):
    """Circular block bootstrap of Sharpe(r1) - Sharpe(r2) on the common sample.
    Returns (point estimate, 95% percentile interval low, high, two-sided p-value).
    The p-value centres the bootstrap distribution on its mean to impose the null of no difference:
    p = share of draws with |draw - mean(draws)| >= |estimate|."""
    d = pd.concat([r1, r2], axis=1).dropna().values
    n = len(d)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block))
    out = []
    for b0 in range(0, reps, batch):
        m = min(batch, reps - b0)
        starts = rng.integers(0, n, size=(m, nb))
        idx = ((starts[:, :, None] + np.arange(block)) % n).reshape(m, -1)[:, :n]
        s = d[idx]                                   # m x n x 2
        mu, sd = s.mean(1), s.std(1, ddof=1)
        sr = mu / sd * np.sqrt(ann)
        out.append(sr[:, 0] - sr[:, 1])
    dist = np.concatenate(out)
    est = sharpe(pd.Series(d[:, 0]), ann) - sharpe(pd.Series(d[:, 1]), ann)
    lo, hi = np.percentile(dist, [2.5, 97.5])
    p = (np.abs(dist - dist.mean()) >= abs(est) - 1e-15).mean()
    return est, lo, hi, p


# ---------------------------------------------------------------------------
# Data loading (same construction as 2_strategies.ipynb, daily frequency)
# ---------------------------------------------------------------------------
def load_ff_daily(data_dir):
    """Ken French daily factors (Mkt-RF, SMB, HML, RF) as decimals."""
    from pathlib import Path
    ff = pd.read_csv(Path(data_dir) / "F-F_Research_Data_Factors_daily.csv", skiprows=4, index_col=0)
    ff = ff[pd.to_numeric(ff.index, errors="coerce").notna()]
    ff.index = pd.to_datetime(ff.index.astype(str).str.strip(), format="%Y%m%d")
    return ff.apply(pd.to_numeric) / 100


def load_daily_extended(author_dir, data_dir, a_daily_csv, oos_start="2024-01-01", a_col="WML"):
    """Authors' daily WML, market excess return and risk-free rate (1927-2023), extended from
    oos_start with our constructed WML (column a_col of a_daily_csv) and Ken French factors."""
    from pathlib import Path
    import scipy.io as sio
    author_dir = Path(author_dir)
    ref_d = pd.read_excel(author_dir / "replication_data.xlsx", sheet_name="daily", usecols=["Time"])
    md = sio.loadmat(author_dir / "CodeBase/Data/alldata_lb(12,2)_d.mat")
    daily = pd.DataFrame({"WML": md["WML"].ravel(), "mkt": md["mkt"].ravel(), "rfr": md["rfr"].ravel()},
                         index=pd.DatetimeIndex(ref_d["Time"], name="date"))
    ff = load_ff_daily(data_dir)
    a_d = pd.read_csv(a_daily_csv, index_col=0, parse_dates=True)
    new_d = a_d.loc[oos_start:, [a_col]].join(ff[["Mkt-RF", "RF"]], how="inner")
    new_d.columns = ["WML", "mkt", "rfr"]
    return pd.concat([daily, new_d])
