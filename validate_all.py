"""Run the integrated pipeline, current-family tests, and a separate 11.16 audit.

Run this file from PyCharm with the project interpreter and no arguments.
All logs and the machine-readable status are written under validation/.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from p053.paths import BASELINE, RESULTS, VALIDATION
DEST = VALIDATION


def compare_main_metrics(strict_legacy=False):
    import pandas as pd
    records = []
    meta_path = RESULTS / 'I_selection_metadata.json'
    expanded = meta_path.is_file() and json.loads(meta_path.read_text(encoding='utf-8')).get('candidate_count') == 15
    fields = {
        "headline_1935-2023": ["Sharpe net"],
        "headline_2006-2026": ["Sharpe net"],
        "headline_2024-2026": ["Sharpe net"],
        "selection_bootstrap": ["p adjusted (21d)", "p adjusted (63d)", "p adjusted (252d)"],
        "capacity_candidates": ["capacity low ($M, 1-day trading)", "capacity high ($M, 5-day trading)"],
    }
    for sheet, columns in fields.items():
        old = pd.read_excel(BASELINE / "I_summary_20261116.xlsx", sheet_name=sheet, index_col=0)
        new = pd.read_excel(RESULTS / "I_summary.xlsx", sheet_name=sheet, index_col=0)
        if expanded:
            from p053.final_comparison import VALUE_MOMENTUM
            assert set(new.index) == set(old.index) | {VALUE_MOMENTUM}, f"Unexpected candidate family: {sheet}"
        else:
            assert set(old.index) == set(new.index), f"Frozen candidates changed: {sheet}"
        for name in old.index:
            for metric in columns:
                a, b = old.loc[name, metric], new.loc[name, metric]
                records.append({"table": sheet, "strategy": name, "metric": metric,
                    "baseline": a, "integrated": b, "change": b - a,
                    "within_1e-8": bool((pd.isna(a) and pd.isna(b)) or abs(a-b) <= 1e-8)})
    table = pd.DataFrame(records)
    table.to_csv(DEST / "key_metric_comparison.csv", index=False)
    assert len(table) == 112
    matches = int(table['within_1e-8'].sum())
    if strict_legacy or not expanded:
        assert table['within_1e-8'].all(), 'Frozen main metrics changed'
    label = 'MATCH' if matches == len(table) else 'DIFF'
    print(f"LEGACY AUDIT {label}: {matches}/112 match; {112-matches} differ. "
          'Expanded-family correctness is tested separately; old baseline is not overwritten.', flush=True)
    return {"comparisons": len(table), "matches": matches, "differences": 112-matches,
            "legacy_reference_status": label, "expanded_family": expanded,
            "max_absolute_change": float(table.change.abs().max())}


def check_environment():
    """Check that every package pinned in requirements.txt is installed; report version differences.
    A global `pip check` also runs, but conflicts between unrelated packages in a shared environment
    (for example a conda base environment) are recorded as a warning and do not stop validation."""
    from importlib import metadata
    missing, differs = [], []
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        name, _, pin = line.partition("==")
        try:
            installed = metadata.version(name)
        except metadata.PackageNotFoundError:
            if name in {"jupyterlab", "ipykernel"}:   # editors only; the runner does not need them
                differs.append(f"{name} not installed (optional)")
            else:
                missing.append(name)
            continue
        if pin and installed != pin:
            differs.append(f"{name} {installed} (pinned {pin})")
    print("\n=== environment_check ===", flush=True)
    if differs:
        print("Installed versions differ from requirements.txt pins: " + "; ".join(differs), flush=True)
    pip = subprocess.run([sys.executable, "-m", "pip", "check"], capture_output=True, text=True)
    if pip.returncode:
        print("Warning: pip check reports conflicts outside this project's requirements:\n" + pip.stdout.strip(),
              flush=True)
    if missing:
        raise RuntimeError("Missing required packages: " + ", ".join(missing)
                           + ". Install them with: pip install -r requirements.txt")
    print("Required packages present.", flush=True)
    return {"missing": missing, "version_differences": differs, "pip_check_exit_code": pip.returncode}


def run_step(name, arguments, status):
    start = time.monotonic()
    env = os.environ.copy()
    env.update(PYTHONPATH=str(ROOT / "src"), PYTHONIOENCODING="utf-8", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    for variable, folder in [("IPYTHONDIR", "ipython"), ("MPLCONFIGDIR", "matplotlib"), ("NUMBA_CACHE_DIR", "numba")]:
        path = ROOT / ".runtime" / folder
        path.mkdir(parents=True, exist_ok=True)
        env[variable] = str(path)
    command = [sys.executable, "-u", *[str(x) for x in arguments]]
    print(f"\n=== {name} ===", flush=True)
    with (DEST / f"{name}.log").open("w", encoding="utf-8") as log:
        log.write("Command: " + json.dumps(command) + "\n\n")
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for line in process.stdout:
            log.write(line)
            print(line, end="", flush=True)
        exit_code = process.wait()
    step = {"name": name, "exit_code": exit_code, "elapsed_seconds": round(time.monotonic()-start, 3),
            "command": command, "log": f"{name}.log"}
    status["steps"].append(step)
    (DEST / "validation_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    print(f"{name}: exit={exit_code}, elapsed={step['elapsed_seconds']:.1f}s", flush=True)
    if exit_code:
        raise RuntimeError(f"{name} failed; see {DEST / (name + '.log')}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-pipeline", action="store_true", help="explicitly reuse the completed A-K outputs")
    parser.add_argument('--strict-legacy', action='store_true', help='require all 112 old 14-strategy reference values to match; expected to fail for changed upstream inputs')
    args = parser.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    status = {"status": "RUNNING", "started_utc": datetime.now(timezone.utc).isoformat(),
              "python": sys.version, "executable": sys.executable, "platform": platform.platform(),
              "pipeline_requested": not args.skip_pipeline, "steps": []}
    try:
        h_input = RESULTS / "H_turnover_monthly.csv"
        if not h_input.is_file():
            raise FileNotFoundError(
                "Required original input results/H_turnover_monthly.csv is missing; "
                "restore it from the original 11.16 ZIP before validation. No automatic generation is enabled.")
        status["H_input"] = {"mode": "read_original_csv_only", "path": "results/H_turnover_monthly.csv",
                             "bytes": h_input.stat().st_size,
                             "sha256": hashlib.sha256(h_input.read_bytes()).hexdigest()}
        run_step("test_project_paths", [ROOT / "tests/test_project_paths.py"], status)
        status["environment"] = check_environment()
        if not args.skip_pipeline:
            run_step("run_all_A_K", [ROOT / "run_all.py"], status)
        for filename in ["test_portfolio_accounting.py", "test_strategies.py", "test_momentum_figures.py",
                         "test_timing_regimes.py", "test_capacity_sensitivity.py", "test_execution_costs.py",
                         "verify_full_ledger.py"]:
            run_step(filename.removesuffix(".py"), [ROOT / "tests" / filename], status)
        run_step("test_exploratory", [ROOT / "tests/test_exploratory.py"], status)
        if (RESULTS / 'I_selection_metadata.json').is_file():
            run_step('test_value_momentum', [ROOT/'tests/test_value_momentum.py', '--history'], status)
            run_step('test_final_comparison', [ROOT/'tests/test_final_comparison.py'], status)
        start = time.monotonic()
        comparison = compare_main_metrics(args.strict_legacy)
        status["steps"].append({"name": "compare_main_metrics", "exit_code": 0,
                                "elapsed_seconds": time.monotonic()-start, **comparison})
        status["status"] = "PASS" if not args.skip_pipeline else "PASS_USING_EXISTING_PIPELINE_OUTPUTS"
        status['legacy_reference_status'] = comparison['legacy_reference_status']
        status['expanded_family'] = comparison['expanded_family']
    except Exception as error:
        status["status"] = "FAIL"
        status["error"] = repr(error)
        raise
    finally:
        status["finished_utc"] = datetime.now(timezone.utc).isoformat()
        (DEST / "validation_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    print(f"\nINTEGRATED VALIDATION: {status['status']}", flush=True)
    print('Legacy-reference differences are reported separately from current-family validation. K diagnostics retain their original DM/WML scope.', flush=True)


if __name__ == "__main__":
    main()
