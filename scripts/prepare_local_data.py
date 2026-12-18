"""Import authorized ZIP inputs without overwriting source or different existing data."""
from pathlib import Path
import argparse
import json
import shutil
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
CACHES = {"C_rt_params.csv", "D_underlying_turnover.csv", "D_adv_monthly.csv",
          "F_weekly_returns.parquet", "H_turnover_monthly.csv"}


def copy_entry(archive, info, relative, dry_run=False):
    relative = Path(relative)
    target = (ROOT / relative).resolve()
    if not target.is_relative_to(ROOT) or relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Archive path escapes the project")
    if dry_run:
        print(f"Would import {relative} ({info.file_size:,} bytes)")
        return
    if target.exists():
        checksum = 0
        with target.open("rb") as stream:
            for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                checksum = zlib.crc32(block, checksum)
        if target.stat().st_size != info.file_size or checksum != info.CRC:
            raise FileExistsError(f"Different file exists: {relative}. Use a new version directory.")
        print(f"Kept identical input: {relative}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with archive.open(info) as source, target.open("xb") as destination:
        shutil.copyfileobj(source, destination, length=8 * 1024 * 1024)
    print(f"Imported {relative}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--supplement", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    imported = []
    with zipfile.ZipFile(args.base) as archive:
        for info in archive.infolist():
            parts = Path(info.filename).parts
            if info.is_dir() or len(parts) < 3 or parts[0] == "__MACOSX" or any(p.startswith("._") for p in parts):
                continue
            relative = Path(*parts[1:])
            if relative.parts[0] == "data":
                target = relative
            elif relative.parts[0] in {"author_package", "baseline"}:
                target = Path("data") / relative
            elif relative.as_posix() == "code/output/I_summary.xlsx":
                target = Path("data/baseline/I_summary_20261116.xlsx")
            elif len(relative.parts) == 3 and relative.parts[:2] == ("code", "output") and relative.name in CACHES:
                target = Path("results") / relative.name
            else:
                continue
            copy_entry(archive, info, target, args.dry_run)
            imported.append(target.as_posix())
    with zipfile.ZipFile(args.supplement) as archive:
        for info in archive.infolist():
            parts = Path(info.filename).parts
            if info.is_dir() or "__MACOSX" in parts or any(p.startswith("._") for p in parts):
                continue
            if Path(info.filename).suffix not in {".py", ".csv", ".tex"}:
                continue
            target = Path("provenance/original_submission") / Path(info.filename).name
            copy_entry(archive, info, target, args.dry_run)
            imported.append(target.as_posix())
    if not args.dry_run:
        (ROOT / "results/reports").mkdir(parents=True, exist_ok=True)
        (ROOT / "results/validation").mkdir(parents=True, exist_ok=True)
        (ROOT / "results/validation/imported_inputs.json").write_text(json.dumps(imported, indent=2), encoding="utf-8")
    print(f"Input paths checked: {len(imported)}. Source code was not replaced.")


if __name__ == "__main__":
    main()
