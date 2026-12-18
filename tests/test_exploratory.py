"""Meaningful checks for the exploratory add-on; run after notebooks B and C."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))  # import p053 without installing
from p053.paths import DATA, AUTHOR, BASELINE, RESULTS
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/research/skewt_repair"))
import D_skewt_fixes_oos as variant


def same(a, b, tolerance=1e-11):
    return np.allclose(np.asarray(a, float), np.asarray(b, float), atol=tolerance,
                       rtol=0, equal_nan=True)


def main():
    assert np.isclose(variant.max_drawdown(pd.Series([-.1, .1])), 10.0)
    assert np.isclose(variant.max_drawdown(pd.Series([.1, -.2])), 20.0)
    assert np.isclose(variant.max_drawdown(pd.Series([.1, .1])), 0.0)
    df = variant.load()
    assert df["WML constant 1x"].eq(1).all()
    assert df["WML vol-matched"].dropna().nunique() > 1
    full = variant.build_positions(df)
    tables = variant.evaluate(df, full)
    for table in tables.values():
        assert table["Observations"].nunique() == 1
        assert table["Sample start"].nunique() == 1
        assert table["Sample end"].nunique() == 1
    assert not np.isinf(full.values).any()
    assert full.min().min() >= variant.W_MIN
    assert full.max().max() <= variant.W_MAX
    for name in full:
        if name.endswith(" | signed"):
            nonbear = df.Ib_bear.ne(1)
            assert full.loc[nonbear, name].dropna().ge(0).all()
    for cutoff in ["1987-10-30", "2009-03-31", "2024-06-28"]:
        prefix = df.loc[:cutoff]
        assert same(variant.build_positions(prefix), full.loc[:cutoff]), cutoff
    rng = np.random.default_rng(7)
    changed = df.copy()
    after = changed.index > "2009-03-31"
    changed.loc[after, "WML_ret"] = rng.normal(0, .03, after.sum())
    changed.loc[after, "risk"] = rng.normal(0, .01, after.sum())
    changed.loc[after, "rho"] = rng.uniform(-.8, .8, after.sum())
    changed["rvwml"] = np.log1p(changed.WML_ret).pow(2).rolling(126).sum().shift(1) / 6
    assert same(variant.build_positions(changed).loc[:"2009-03-31"], full.loc[:"2009-03-31"])
    original = Path(__file__).resolve().parents[1] / "provenance/original_submission"
    spec = importlib.util.spec_from_file_location("submitted_variant", original / "D_skewt_fixes_oos.py")
    submitted = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(submitted)
    submitted.OUT = original
    source_df = submitted.load()
    source_positions = submitted.build_positions(source_df)
    variant.OUT = original
    repaired_positions = variant.build_positions(variant.load())
    assert same(source_positions, repaired_positions)
    saved = pd.read_csv(original / "D_variant_positions.csv", index_col=0, parse_dates=True)
    assert same(saved[source_positions.columns], source_positions)
    variant.OUT = RESULTS
    current_positions = variant.build_positions(variant.load())
    integrated = pd.read_csv(variant.OUT / "C_repair_positions.csv", index_col=0, parse_dates=True)
    assert same(current_positions, integrated[current_positions.columns], 1e-10), \
        "Integrated C and standalone exploratory positions disagree"
    print("PASS: initial-capital drawdown, true constant benchmark, variable vol-matched benchmark, common-sample comparisons, "
          "position bounds, signed-rule constraint, truncation, future perturbation, "
          "unchanged exploratory equations and submitted-position reproduction.")


if __name__ == "__main__":
    main()
