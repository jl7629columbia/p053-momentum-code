"""Execute A-K and both standalone exploratory scripts; export portable HTML reports. Run from any directory.
`python run_all.py --only A --figures-only` reruns only notebook A's setup cell and figure section."""

import argparse
import ast
import os
import sys
import time
import traceback
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from p053.paths import RESULTS, REPORTS, VALIDATION
for variable, directory in [("IPYTHONDIR", "ipython"), ("MPLCONFIGDIR", "matplotlib"),
                            ("NUMBA_CACHE_DIR", "numba")]:
    location = ROOT / ".runtime" / directory
    location.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault(variable, str(location))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

import matplotlib
import nbformat
from IPython.core.interactiveshell import InteractiveShell
from IPython.display import display
from IPython.utils.capture import capture_output
from matplotlib_inline.backend_inline import configure_inline_support, flush_figures
from nbconvert import HTMLExporter

# =============================================================================
# Parameters
# =============================================================================

ROOT = Path(__file__).resolve().parent  # Project directory.
NOTEBOOKS = [  # Execution order: label and notebook file in notebooks/.
    ("A", "01_build_momentum.ipynb"), ("B", "02_strategies.ipynb"), ("C", "03_skewt.ipynb"),
    ("D", "04_costs_hedging_capacity.ipynb"), ("E", "05_crash_hedge_significance.ipynb"),
    ("F", "06_crowding_reversal.ipynb"), ("G", "07_borrow_robustness.ipynb"),
    ("H", "08_crash_model_winners.ipynb"), ("I", "09_final_framework.ipynb"),
    ("J", "10_timing_decay_states.ipynb"), ("K", "11_execution_capacity.ipynb"),
]
INLINE_BACKEND = "module://matplotlib_inline.backend_inline"  # Figures embedded in the notebook.
FIGURE_TAGS = {"setup", "figures"}  # Cells run by --figures-only (notebook A).


# =============================================================================
# Execute one notebook
# =============================================================================


def execute(notebook, path, tags=None):
    """Execute sequential Python cells with rich output, without a background server.
    With tags, only cells carrying one of those metadata tags run; other cells keep their saved outputs."""
    namespace = {"display": display, "__name__": "__main__"}
    shell = InteractiveShell.instance()
    matplotlib.use(INLINE_BACKEND)
    configure_inline_support(shell, INLINE_BACKEND)
    count = 0
    def selected(cell):
        return tags is None or bool(set(tags) & set(cell.get("metadata", {}).get("tags", [])))
    if tags is not None:
        count = max([c.get("execution_count") or 0 for c in notebook.cells
                     if c.cell_type == "code" and not selected(c)] or [0])
    for index, cell in enumerate(notebook.cells):
        if cell.cell_type != "code":
            continue
        if not selected(cell):
            continue
        count += 1
        print(f"  Cell {index + 1}", flush=True)
        error = None
        with capture_output() as captured:
            try:
                tree = ast.parse(cell.source)
                last = tree.body.pop() if tree.body and isinstance(tree.body[-1], ast.Expr) else None
                exec(compile(tree, str(path), "exec"), namespace)
                if last is not None:
                    value = eval(compile(ast.Expression(last.value), str(path), "eval"), namespace)
                    if value is not None:
                        display(value)
                flush_figures()
            except Exception as exc:
                error = exc
                traceback.print_exc()
        cell.execution_count = count
        cell.outputs = []
        for name in ["stdout", "stderr"]:
            value = getattr(captured, name)
            if value:
                cell.outputs.append(nbformat.v4.new_output("stream", name=name, text=value))
                print(value, end="", flush=True)
        for output in captured.outputs:
            cell.outputs.append(nbformat.v4.new_output("display_data", data=output.data, metadata=output.metadata))
        if error is not None:
            cell.outputs.append(nbformat.v4.new_output("error", ename=type(error).__name__, evalue=str(error), traceback=[]))
            nbformat.write(notebook, path)
            raise error


# =============================================================================
# Run
# =============================================================================


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=[label for label, _ in NOTEBOOKS])
    parser.add_argument("--figures-only", action="store_true",
                        help="with --only A: run only the setup cell and section 8 (figures); keep the other saved outputs")
    args = parser.parse_args()
    if args.figures_only and args.only != "A":
        parser.error("--figures-only requires --only A")
    if args.only in (None, "H") and not (RESULTS / "H_turnover_monthly.csv").is_file():
        raise FileNotFoundError(
            "Required original input results/H_turnover_monthly.csv is missing. "
            "Copy it from the original momentum_priority1_fixed_20261116.zip, or import that archive "
            "with prepare_local_data.py in a fresh source checkout. H does not generate this file.")
    REPORTS.mkdir(parents=True, exist_ok=True)
    VALIDATION.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc).isoformat()
    os.chdir(ROOT / "notebooks")
    for label, filename in NOTEBOOKS:
        if args.only and args.only != label:
            continue
        start = time.time()
        print(f"Executing {label}: {filename}", flush=True)
        path = ROOT / "notebooks" / filename
        notebook = nbformat.read(path, as_version=4)
        execute(notebook, path, FIGURE_TAGS if args.figures_only else None)
        nbformat.write(notebook, path)
        html, _ = HTMLExporter().from_notebook_node(notebook)
        (REPORTS / f"Notebook_{label}_corrected.html").write_text(html, encoding="utf-8")
        print(f"Completed {label} in {time.time()-start:.1f}s", flush=True)
    if args.only is None:
        for filename in ["D_skewt_fixes.py", "D_skewt_fixes_oos.py"]:
            path = ROOT / "scripts/research/skewt_repair" / filename
            print(f"Executing exploratory add-on: {filename}", flush=True)
            subprocess.run([sys.executable, "-u", str(path)], cwd=ROOT, check=True)
        (VALIDATION / "latest_pipeline.json").write_text(json.dumps({
            "status": "PASS", "started_utc": started,
            "finished_utc": datetime.now(timezone.utc).isoformat(),
            "notebooks": [label for label, _ in NOTEBOOKS],
            "exploratory_addons": ["D_skewt_fixes.py", "D_skewt_fixes_oos.py"],
            "main_strategy_selection": (json.loads((RESULTS / 'I_selection_metadata.json').read_text(encoding='utf-8'))
                                        if (RESULTS / 'I_selection_metadata.json').is_file() else 'legacy 14-candidate comparison')}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
