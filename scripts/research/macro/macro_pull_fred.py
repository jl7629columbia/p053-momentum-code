"""Download daily macro series from FRED (public, no account needed) for momentum crash signals.

Exploratory, follow-up to the December 1 MT review (macro and rate events such as 2022).
Writes data/macro/fred_daily.csv. Run: python scripts/research/macro/macro_pull_fred.py
"""
import io
import sys
import urllib.request
from pathlib import Path

import pandas as pd

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT / "src"))
from p053.paths import DATA  # noqa: E402

SERIES = {
    "DGS10": "10-year Treasury yield",
    "DGS2": "2-year Treasury yield",
    "T10Y2Y": "10-year minus 2-year Treasury spread",
    "DFF": "Effective federal funds rate",
    "BAA10Y": "Moody's Baa corporate yield minus 10-year Treasury",
    "VIXCLS": "CBOE VIX",
}

if __name__ == "__main__":
    out = DATA / "macro"
    out.mkdir(parents=True, exist_ok=True)
    frames = []
    for sid, name in SERIES.items():
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=60).read().decode()
        s = pd.read_csv(io.StringIO(raw), index_col=0, parse_dates=True, na_values=".").iloc[:, 0].rename(sid)
        frames.append(s)
        print(f"  {sid:7s} {name}: {s.dropna().index.min():%Y-%m-%d} to {s.dropna().index.max():%Y-%m-%d}")
    df = pd.concat(frames, axis=1).sort_index()
    df.to_csv(out / "fred_daily.csv")
    print(f"Saved {len(df):,} days to {out / 'fred_daily.csv'}")
