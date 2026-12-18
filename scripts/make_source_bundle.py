"""Export the GitHub-style source tree with cleared notebook outputs."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = {"README.md", "CHANGELOG.md", "requirements.txt", ".gitignore", ".gitattributes",
              "run_all.py", "validate_all.py", "pyproject.toml"}


def source_paths():
    """Include maintained source/docs, never raw inputs or presentation data."""
    files = [ROOT / name for name in sorted(ROOT_FILES)]
    groups = {
        "src/p053": {".py"}, "notebooks": {".ipynb"}, "tests": {".py"},
        "scripts": {".py", ".md"}, "configs": {".yaml", ".yml"},
        "docs": {".md", ".json"}, "reports": {".md", ".pptx", ".pdf"},
        "app": {".py", ".md", ".css"},
    }
    for folder, suffixes in groups.items():
        for path in (ROOT / folder).rglob("*"):
            parts = path.relative_to(ROOT / folder).parts
            if not path.is_file() or any(part.startswith("._") or part == "__pycache__" for part in parts):
                continue
            if folder == "app" and parts[0] == "data":
                continue
            if path.suffix in suffixes:
                files.append(path)
    files += [ROOT / "app/requirements.txt", ROOT / ".streamlit/config.toml",
              ROOT / "provenance/sources.json", ROOT / "provenance/H_original_input.json",
              ROOT / "provenance/execution_protocol.json",
              ROOT / "data/README.md", ROOT / "results/README.md"]
    if (ROOT / "provenance/selection15_summary.json").is_file():
        files.append(ROOT / "provenance/selection15_summary.json")
    return sorted(set(files))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT.parent / "p053_sources")
    args = parser.parse_args()
    dest = args.output.resolve()
    if dest == ROOT or dest.is_relative_to(ROOT) or dest.exists() or dest.with_suffix(".zip").exists():
        raise FileExistsError("Choose a new output directory outside the full project")
    files = source_paths()
    assert all(p.is_file() for p in files)
    dest.mkdir(parents=True)
    manifest = []
    for path in files:
        relative = path.relative_to(ROOT)
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".ipynb":
            notebook = json.loads(path.read_text(encoding="utf-8"))
            notebook.get("metadata", {}).pop("widgets", None)
            for cell in notebook["cells"]:
                cell.pop("attachments", None)
                if cell["cell_type"] == "code":
                    cell["execution_count"] = None
                    cell["outputs"] = []
            target.write_text(json.dumps(notebook, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            shutil.copy2(path, target)
        manifest.append({"path": relative.as_posix(), "bytes": target.stat().st_size,
                         "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
    dest.with_name(dest.name + "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    with zipfile.ZipFile(dest.with_suffix(".zip"), "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(dest.rglob("*")):
            if path.is_file():
                archive.write(path, arcname=(Path(ROOT.name) / path.relative_to(dest)).as_posix())
    print(f"Source files: {len(manifest)}")
    print(f"GitHub-style folder: {dest}")
    print(f"Upload archive: {dest.with_suffix('.zip')}")


if __name__ == "__main__":
    main()
