"""Annual expanding-window crash forecasts from Notebook H."""
import numpy as np
import pandas as pd


def logit_fit(X, yy, lam=1.0, iters=100):
    """Ridge-penalized logistic regression by Newton's method (intercept not penalized)."""
    Z = np.column_stack([np.ones(len(X)), X])
    b = np.zeros(Z.shape[1])
    P = lam * np.eye(Z.shape[1]); P[0, 0] = 0.0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-Z @ b))
        H = Z.T @ (Z * (p * (1 - p))[:, None]) + P
        step = np.linalg.solve(H, Z.T @ (yy - p) - P @ b)
        b += step
        if np.abs(step).max() < 1e-10:
            break
    return b, H


def walk_forward(X_all, y, cols, eval_start, end=None, *, fit_start="1930-01", lam=1.0, alarm_q=.90):
    """Refit every January on data up to the previous December; return out-of-sample crash probabilities and the
    real-time alarm threshold (alarm_q quantile of the in-sample fitted probabilities)."""
    d = X_all[cols].join(y.rename("y")).loc[fit_start:end].dropna(subset=cols)
    prob, thr = pd.Series(np.nan, index=d.index), pd.Series(np.nan, index=d.index)
    for yr in range(int(eval_start[:4]), d.index[-1].year + 1):
        tr = d.loc[:f"{yr - 1}-12"].dropna()
        te = d.loc[f"{yr}-01":f"{yr}-12"]
        if len(te) == 0:
            continue
        mu, sd = tr[cols].mean(), tr[cols].std().replace(0, 1)
        b, _ = logit_fit(((tr[cols] - mu) / sd).values, tr["y"].values, lam=lam)
        f = lambda Z: 1 / (1 + np.exp(-(b[0] + ((Z[cols] - mu) / sd).values @ b[1:])))
        prob.loc[te.index] = f(te)
        thr.loc[te.index] = np.quantile(f(tr), alarm_q)
    return prob.loc[eval_start:], thr.loc[eval_start:]
