"""Project-relative paths. Every notebook, script and test takes its folders from here.

Defaults follow the repository layout. Environment variables let a team member keep large local
inputs elsewhere without copying them:
    P053_DATA_DIR      CRSP parquet and Fama-French files              (default: data/)
    P053_AUTHOR_DIR    authors' replication package                     (default: data/author_package/)
    P053_BASELINE_DIR  frozen 11.16 reference outputs                   (default: data/baseline/)
    P053_RESULTS_DIR   everything the pipeline writes; can be rebuilt   (default: results/)
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _folder(variable, default):
    return Path(os.environ.get(variable, default)).expanduser().resolve()


DATA = _folder("P053_DATA_DIR", ROOT / "data")
AUTHOR = _folder("P053_AUTHOR_DIR", ROOT / "data" / "author_package")    # independent of P053_DATA_DIR
BASELINE = _folder("P053_BASELINE_DIR", ROOT / "data" / "baseline")       # independent of P053_DATA_DIR
RESULTS = _folder("P053_RESULTS_DIR", ROOT / "results")
REPORTS = RESULTS / "reports"          # HTML notebook reports and figures
VALIDATION = RESULTS / "validation"    # validate_all.py logs and status
RESULTS.mkdir(parents=True, exist_ok=True)
