"""Fail early on relocated notebook input paths and broken local guide links."""
import ast
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    notebook = ROOT / "notebooks/11_execution_capacity.ipynb"
    cells = json.loads(notebook.read_text())["cells"]
    found = False
    for cell in cells:
        if cell["cell_type"] != "code":
            continue
        for node in ast.parse("".join(cell["source"])).body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "protocol" for t in node.targets):
                # Evaluate the actual input-reading expression without executing K's expensive research.
                value = eval(compile(ast.Expression(node.value), str(notebook), "eval"),
                             {"json": json, "ea": SimpleNamespace(ROOT=ROOT)})
                assert isinstance(value, dict) and value, "K protocol must be a nonempty JSON object"
                found = True
    assert found, "K must declare its execution protocol"
    links = 0
    for path in (ROOT / "notebooks").glob("*.ipynb"):
        if path.name.startswith("._"):
            continue
        for cell in json.loads(path.read_text())["cells"]:
            if cell["cell_type"] != "markdown":
                continue
            for target in re.findall(r"\[[^\]\n]+\]\(([^)]+)\)", "".join(cell["source"])):
                target = target.strip("<>").split("#")[0]
                if not target or re.match(r"\w+://|mailto:", target):
                    continue
                # Bracketed mathematical expressions such as [factors](t) are not guide paths.
                if not Path(target).suffix and not target.startswith("."):
                    continue
                assert (path.parent / target).exists(), f"Broken notebook link: {path.name} -> {target}"
                links += 1
    print(f"PASS: K reads its actual protocol at the current path; {links} local notebook guide links resolve.")


if __name__ == "__main__":
    main()
