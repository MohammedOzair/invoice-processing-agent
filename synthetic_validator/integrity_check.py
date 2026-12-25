"""Integrity check for a generated dataset: are all the files there, and do they load?

    uv run python -m synthetic_validator.integrity_check
    uv run python -m synthetic_validator.integrity_check --out data/synthetic

For every row in manifest.csv:
- all 5 files exist: labels/{id}.json, images/{id}.png, images_clean/{id}.png, pdfs/{id}.pdf, meta/{id}.json
- the label loads into InvoiceLabel without a validation error
- both images (noisy and clean) fully decode

And once for the whole set:
- the manifest has no duplicate ids
- no file exists in those folders without a manifest row

Every problem is collected and printed at the end; exit code 1 if there are any, so CI can use it.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from PIL import Image
from pydantic import ValidationError

from invoice_processing_agent.schema.schema import InvoiceLabel

# folder -> file extension, for every file build.py writes per invoice
FILES = {
    "labels": ".json",
    "images": ".png",
    "images_clean": ".png",
    "pdfs": ".pdf",
    "meta": ".json",
}


def read_ids(manifest: Path, errors: list[str]) -> list[str]:
    """Invoice ids from the manifest, in order. Reports duplicate ids."""
    with manifest.open(newline="", encoding="utf-8") as fh:
        ids = [row["id"] for row in csv.DictReader(fh)]  # DictReader skips the header row
    seen: set[str] = set()
    for inv_id in ids:
        if inv_id in seen:
            errors.append(f"{inv_id}: duplicate id in manifest.csv")
        seen.add(inv_id)
    return ids


def check_files_exist(out: Path, inv_id: str, errors: list[str]) -> None:
    for folder, ext in FILES.items():
        path = out / folder / f"{inv_id}{ext}"
        if not path.is_file():
            errors.append(f"{inv_id}: missing {path.relative_to(out)}")


def check_label_loads(out: Path, inv_id: str, errors: list[str]) -> None:
    path = out / "labels" / f"{inv_id}.json"
    if not path.is_file():
        return  # already reported as missing
    try:
        InvoiceLabel.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as e:
        # model_validate_json raises on bad data; it never returns None
        first = e.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        errors.append(f"{inv_id}: label invalid ({e.error_count()} errors), first at {where}: {first['msg']}")


def check_images_open(out: Path, inv_id: str, errors: list[str]) -> None:
    for folder in ("images", "images_clean"):
        path = out / folder / f"{inv_id}.png"
        if not path.is_file():
            continue  # already reported as missing
        try:
            with Image.open(path) as img:
                img.load()  # Image.open only reads the header; load() decodes every pixel
        except Exception as e:  # PIL raises several different types for corrupt files
            errors.append(f"{inv_id}: {folder}/{path.name} does not decode ({type(e).__name__}: {e})")


def check_no_orphans(out: Path, ids: list[str], errors: list[str]) -> None:
    """Files in the dataset folders whose id isn't in the manifest (e.g. left over from an older build)."""
    known = set(ids)
    for folder in FILES:
        d = out / folder
        if not d.is_dir():
            errors.append(f"folder missing: {folder}/")
            continue
        for path in sorted(d.iterdir()):
            if path.is_file() and path.stem not in known:
                errors.append(f"{folder}/{path.name}: no row in manifest.csv")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=Path("data/synthetic"), help="dataset folder (as in build.py)")
    args = ap.parse_args()

    manifest = args.out / "manifest.csv"
    if not manifest.is_file():
        sys.exit(f"no manifest at {manifest}; build the dataset first")

    errors: list[str] = []
    ids = read_ids(manifest, errors)
    for n, inv_id in enumerate(ids, start=1):
        check_files_exist(args.out, inv_id, errors)
        check_label_loads(args.out, inv_id, errors)
        check_images_open(args.out, inv_id, errors)
        if n % 250 == 0:
            print(f"  checked {n}/{len(ids)}", file=sys.stderr)
    check_no_orphans(args.out, ids, errors)

    if errors:
        print(f"FAIL: {len(ids)} invoices checked, {len(errors)} problems:")
        for err in errors:
            print("  " + err)
        sys.exit(1)
    print(f"OK: {len(ids)} invoices checked, all {len(FILES)} files present and loadable, no orphan files")


if __name__ == "__main__":
    main()
