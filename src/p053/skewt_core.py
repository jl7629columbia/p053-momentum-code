"""Core skew-t functions translated from the authors' MATLAB routines (sktFilter22.m, priorsDaily.m, est_skt_initval.m,
eskt_moments.m, eskt_qtl.m, realTimeDaily.m, ecoEvalDaily.m). Imported by C_skewt.ipynb."""
import numpy as np
import pandas as pd
from math import lgamma, log, pi, tanh, exp, sqrt
from numba import njit
from scipy import stats, optimize, special

C_RHO = 0.95

@njit(cache=True)
def skt_filter(y, b, f0, eta, store):
    """Translation of the authors' sktFilter22.m (AR=0, Skew=1).
    y: return series; b: three score loadings; f0: initial [mu, log sigma, transformed rho]; eta = inverse degrees of freedom.
    Returns (negative mean log likelihood, mu path, sigma-squared path, rho path); paths have length T+1, ending with the next-period forecast."""
    T = y.shape[0]
    cost = lgamma((eta + 1) / (2 * eta)) - lgamma(1 / (2 * eta)) - 0.5 * (log(1 / eta) + log(pi))
    f1, f2, f3 = f0[0], f0[1], f0[2]
    n = T + 1 if store else 1
    MU = np.empty(n); S2 = np.empty(n); RH = np.empty(n)
    ll = 0.0
    c = C_RHO
    for t in range(T):
        sig2 = exp(2 * f2)
        crho = c * tanh(f3)
        if store:
            MU[t] = f1; S2[t] = sig2; RH[t] = crho
        eps = y[t] - f1
        sg = 1.0 if eps > 0 else (-1.0 if eps < 0 else 0.0)
        eps2 = eps * eps
        z2 = eps2 / sig2
        a = (1 - sg * crho) ** 2
        ll += -0.5 * log(sig2) - ((1 + eta) / (2 * eta)) * log(1 + (eta * eps2) / (a * sig2))
        w = (1 + eta) / (a + eta * z2)
        N1 = (w * eps) / sig2
        N2 = (w * z2 - 1) / (2 * sig2)
        N3 = -(sg / (1 - sg * crho)) * w * z2
        j1, j2, j3 = 1.0, 2 * sig2, (c * c - crho * crho) / c
        i1 = (1 + eta) / ((1 + 3 * eta) * (1 - crho * crho) * sig2)
        i2 = 1 / (2 * (1 + 3 * eta) * sig2 * sig2)
        i3 = (3 * (1 + eta)) / ((1 + 3 * eta) * (1 - crho * crho))
        s1 = j1 * N1 / (sqrt(j1 * j1 * i1) + 1e-10)
        s2 = j2 * N2 / (sqrt(j2 * j2 * i2) + 1e-10)
        s3 = j3 * N3 / (sqrt(j3 * j3 * i3) + 1e-10)
        f1 += b[0] * s1
        f2 += b[1] * s2
        f3 += b[2] * s3
    if store:
        MU[T] = f1; S2[T] = exp(2 * f2); RH[T] = c * tanh(f3)
    LL = -cost - ll / T
    if LL != LL:
        LL = np.inf
    return LL, MU, S2, RH


def gampdf(x, a, scale):
    return stats.gamma.pdf(x, a, scale=scale)


def log_prior(b, eta):
    """Authors' priorsDaily.m: 1/eta ~ Gamma(2, 5), eta<.33; inverse loadings 1/b ~ Gamma(2, 1/b1), b1 = 1-exp(log(.5)/5)."""
    p2 = gampdf(1 / eta, 2, 5) * (eta < .33) if eta > 0 else 0.0
    b1 = 1 - np.exp(np.log(.5) / 5)
    p3 = np.prod(gampdf(1 / np.asarray(b), 2, 1 / b1) / np.asarray(b) ** 2)
    with np.errstate(divide="ignore"):
        return np.log(p2 * p3)


def eskt_moments(mu, sigma, eps, eta):
    C = special.gamma((eta + 1) / (2 * eta)) / (special.gamma(1 / (2 * eta)) * np.sqrt(np.pi / eta))
    d1 = 2 / (1 - eta) * C; d2 = 1 / (1 - 2 * eta); d3 = 4 / (1 - eta) / (1 - 3 * eta) * C
    mu1 = -2 * eps * d1; mu2 = (1 + 3 * eps ** 2) * d2; mu3 = -4 * eps * (1 + eps ** 2) * d3
    m1 = mu + sigma * mu1
    m2 = sigma ** 2 * (mu2 - mu1 ** 2)
    m3 = (mu3 - 3 * mu1 * mu2 + 2 * mu1 ** 3) / (m2 / sigma ** 2) ** 1.5
    return m1, m2, m3


def eskt_qtl(q, mu, sigma, eps, eta):
    q = np.asarray(q, float)
    a, b = 1 - eps, 1 + eps
    idx = q > b / 2
    Q1 = np.nan_to_num(b * stats.t.ppf(q / b, 1 / eta))
    Q2 = np.nan_to_num(a * stats.t.ppf((q - eps) / a, 1 / eta))
    return mu + sigma * (Q1 * (1 - idx) + Q2 * idx)


def init_values(x, qtls=(.05, .5, .95)):
    """Match moments and quantiles to initialize (mu, log sigma, transformed rho), following est_skt_initval.m."""
    s = [x.mean(), x.var(ddof=1), stats.skew(x, bias=True)]
    QQ = np.percentile(x, 100 * np.array(qtls), method="hazen")      # = MATLAB prctile
    def obj(th):
        m1, m2, m3 = eskt_moments(th[0], np.exp(th[1]), np.tanh(th[2]), .3)
        qq = eskt_qtl(qtls, th[0], np.exp(th[1]), np.tanh(th[2]), .3)
        g = np.r_[m1 - s[0], m2 - s[1], m3 - s[2], qq - QQ]
        return g @ g
    r = optimize.minimize(obj, np.zeros(3), method="Nelder-Mead",
                          options={"xatol": 1e-4, "fatol": 1e-10, "maxiter": 100000, "maxfev": 100000})
    return r.x


# ---- fminsearchbnd transformation: x = lb + (ub-lb)*(sin(z)+1)/2
LB = np.array([.001, .001, .001, 0.0])
UB = np.array([.5, .5, .5, .33])

def _to_x(z):
    return np.clip(LB + (UB - LB) * (np.sin(z) + 1) / 2, LB, UB)

def _to_z(x):
    u = 2 * (x - LB) / (UB - LB) - 1
    return 2 * np.pi + np.arcsin(np.clip(u, -1, 1))


def estimate(y, theta0, f0, T_prior):
    """Month-end estimation following realTimeDaily.m: minimize negative mean log likelihood minus log prior / T_prior."""
    def obj(z):
        th = _to_x(z)
        b, eta = th[:3], th[3]
        if eta <= 0:
            return np.inf
        LL = skt_filter(y, b, f0, eta, False)[0]
        lp = log_prior(b, eta)
        v = LL - lp / T_prior
        return v if np.isfinite(v) else np.inf
    r = optimize.minimize(obj, _to_z(np.asarray(theta0, float)), method="Nelder-Mead",
                          options={"xatol": 1e-5, "fatol": 1e-5, "maxiter": 100000, "maxfev": 100000})
    return _to_x(r.x), r.nfev


def estimation_days(dates, start_year=1930):
    """Re-estimate on the final weekday observation of each month, starting with the final trading day of 1929."""
    d = pd.Series(np.arange(len(dates)), index=dates)
    wk = d[d.index.dayofweek < 5]
    est = set(wk.groupby(wk.index.to_period("M")).max().values)
    t0 = int(np.argmax(dates.year >= start_year)) - 1
    est = sorted(i for i in est if i >= t0) 
    if est[0] != t0:
        est = [t0] + est
    return t0, est


def real_time(X, dates, E, T_prior, theta0=(.01, .01, .01, .2), start_year=1930, prev=None, verbose=False):
    """Real-time expanding-window estimation. Returns t0, estimation indices, and params.
       params: DataFrame indexed by estimation date, with columns b1, b2, b3, eta.
       The caller constructs daily state forecasts separately from these parameter estimates.
       prev may contain cached estimates (e.g., 1929–2023); only uncached months are estimated."""
    t0, est = estimation_days(dates, start_year)
    rows = []
    theta = np.asarray(theta0, float)
    done = {} if prev is None else {pd.Timestamp(k): v for k, v in prev.iterrows()}
    for i in est:
        dt = dates[i]
        if dt in done:
            theta = done[dt][["b1", "b2", "b3", "eta"]].values.astype(float)
        else:
            theta, nf = estimate(X[: i + 1], theta, E, T_prior)
            if verbose and len(rows) % 120 == 0:
                print(dt.date(), np.round(theta, 4), nf)
        rows.append([dt, *theta])
    params = pd.DataFrame(rows, columns=["date", "b1", "b2", "b3", "eta"]).set_index("date")
    return t0, est, params


def segments(est, T):
    """Effective date intervals [start, end] for each parameter set; zero-based indices, both endpoints included."""
    ends = list(est[1:]) + [T]
    return [(s, e - 1 if e < T else T - 1) for s, e in zip(est, ends)]


def _ols2_forecast(x1, x2, y, z1, z2, idx):
    """For each j in idx, regress y[s] on b1*x1[s] + b2*x2[s] for s=0..j; forecast b1*z1[j] + b2*z2[j] using cumulative sums."""
    c11, c12, c22 = np.cumsum(x1 * x1), np.cumsum(x1 * x2), np.cumsum(x2 * x2)
    c1y, c2y = np.cumsum(x1 * y), np.cumsum(x2 * y)
    j = np.asarray(idx)
    a, b, d = c11[j], c12[j], c22[j]
    det = a * d - b * b
    with np.errstate(divide="ignore", invalid="ignore"):
        b1 = (d * c1y[j] - b * c2y[j]) / det
        b2 = (a * c2y[j] - b * c1y[j]) / det
        # If the second regressor is zero throughout (no early bear markets), MATLAB's backslash solution sets b2=0 and uses only the first regressor
        deg = np.abs(det) <= 1e-30 * np.maximum(a * d, 1e-300)
        b1 = np.where(deg, c1y[j] / a, b1)
        b2 = np.where(deg, 0.0, b2)
    return b1 * z1[j] + b2 * z2[j]


def bdp_forecasts(X, WML, Ib, E, params, est):
    """Three skew-t mean forecasts following ecoEvalDaily.m; refilter historical states using the current parameter vintage before regression:
       k_risk   : WML[s] ~ 1 + risk[s]
       mu_risk  : WML[s] ~ mu[s] + risk[s] (no intercept)
       risk_Ib  : WML[s] ~ 1 + risk[s]*Ib[s-1]
       risk = -sigma*rho_raw, equivalent to the paper's sigma×rho; negative values indicate left skewness."""
    T = len(X)
    out = np.full((T, 3), np.nan)
    Ibp = np.r_[0.0, Ib]                      # Ibp[s] = Ib[s-1]
    one = np.ones(T + 1)
    for (s, e), (_, p) in zip(segments(est, T), params.iterrows()):
        _, MU, S2, RH = skt_filter(X, p[["b1", "b2", "b3"]].values.astype(float), E, float(p.eta), True)
        risk = -np.sqrt(S2) * RH
        days = np.arange(s, e + 1)
        y = np.r_[WML, np.nan][: T + 1]       # y[s] corresponds to regression row s; row T is unused
        # Fit using rows s=0..j and forecast using row j+1
        def run(x1, x2):
            f = _ols2_forecast(x1[:T], x2[:T], WML, x1[1:], x2[1:], days)
            return f
        out[days, 0] = run(one, risk)
        out[days, 1] = run(MU, risk)
        out[days, 2] = run(one, risk * Ibp[: T + 1])
    return pd.DataFrame(out, columns=["k_risk", "mu_risk", "risk_Ib"])
