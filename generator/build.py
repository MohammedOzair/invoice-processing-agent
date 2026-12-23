"""Build a synthetic invoice dataset.

    uv run python -m generator.build --n 20

Output (under --out, default data/synthetic):
    labels/{id}.json        ground truth (InvoiceLabel) — the answer key
    images/{id}.png         noisy image — the model input
    images_clean/{id}.png   same render, no noise (lets you separate render vs noise errors)
    pdfs/{id}.pdf           vector PDF (has a text layer — don't feed it to the OCR baseline as-is)
    meta/{id}.json          RenderSpec + noise params, for slicing eval results
    manifest.csv            one row per invoice; the source of truth for what's in the set

Determinism: invoice i is generated from Random(f"{seed}:{i}"), so invoice 7 is identical
whether you build 20 or 2000.

Split is by layout: every layout belongs to exactly one split. --val-layouts and
--test-layouts name theirs; every other layout is train. So val and test scores both
measure performance on invoice designs never seen in training, and nothing tuned on
val has seen a test layout.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import time
from pathlib import Path

from generator.noise import apply_noise
from generator.render import Renderer
from generator.sample import LAYOUTS, sample_invoice

NOISE_WEIGHTS = {"none": 0.2, "light": 0.5, "heavy": 0.3}
MANIFEST_COLS = ["id", "layout", "lang", "has_qr", "noise", "split", "n_items", "digits", "date_fmt"]
DEFAULT_VAL_LAYOUTS = "compact"
DEFAULT_TEST_LAYOUTS = "bilingual"


def layout_list(arg: str) -> set[str]:
    """Parse a comma-separated --*-layouts value."""
    names = {x.strip() for x in arg.split(",") if x.strip()}
    unknown = names - set(LAYOUTS)
    if unknown:
        raise argparse.ArgumentTypeError(f"unknown layout(s) {sorted(unknown)}; choose from {list(LAYOUTS)}")
    return names


def assign_split(layout: str, val_layouts: set[str], test_layouts: set[str]) -> str:
    if layout in test_layouts:
        return "test"
    if layout in val_layouts:
        return "val"
    return "train"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--start", type=int, default=0, help="first index; lets you extend a set without regenerating")
    ap.add_argument("--out", type=Path, default=Path("data/synthetic"))
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--val-layouts", type=layout_list, default=DEFAULT_VAL_LAYOUTS,
                    help=f"comma-separated layouts for val (default: {DEFAULT_VAL_LAYOUTS})")
    ap.add_argument("--test-layouts", type=layout_list, default=DEFAULT_TEST_LAYOUTS,
                    help=f"comma-separated layouts for test (default: {DEFAULT_TEST_LAYOUTS})")
    args = ap.parse_args()
    if args.val_layouts & args.test_layouts:
        ap.error(f"layouts in both val and test: {sorted(args.val_layouts & args.test_layouts)}")
    if not set(LAYOUTS) - args.val_layouts - args.test_layouts:
        ap.error("no layouts left for train")

    dirs = {k: args.out / k for k in ("labels", "images", "images_clean", "pdfs", "meta")}
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)

    rows = []
    t0 = time.perf_counter()
    with Renderer(dpi=args.dpi) as r:
        for i in range(args.start, args.start + args.n):
            inv_id = f"inv_{i:05d}"
            rng = random.Random(f"{args.seed}:{i}")

            layout = rng.choice(LAYOUTS)
            label, spec = sample_invoice(rng, layout)
            noise_level = rng.choices(list(NOISE_WEIGHTS), weights=list(NOISE_WEIGHTS.values()))[0]
            split = assign_split(layout, args.val_layouts, args.test_layouts)

            pdf = r.pdf(r.html(label, spec))
            clean = r.png(pdf)
            noisy, noise_params = apply_noise(clean, noise_level, rng)

            (dirs["labels"] / f"{inv_id}.json").write_text(label.model_dump_json(indent=2), encoding="utf-8")
            (dirs["pdfs"] / f"{inv_id}.pdf").write_bytes(pdf)
            clean.save(dirs["images_clean"] / f"{inv_id}.png")
            noisy.save(dirs["images"] / f"{inv_id}.png")
            meta = {"id": inv_id, "seed": args.seed, "index": i, "split": split,
                    "spec": spec.model_dump(mode="json"), "noise": noise_params}
            (dirs["meta"] / f"{inv_id}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

            rows.append({
                "id": inv_id, "layout": layout, "lang": spec.lang, "has_qr": spec.has_qr, "noise": noise_level,
                "split": split, "n_items": len(label.line_items), "digits": spec.digits, "date_fmt": spec.date_fmt,
            })
            if (i - args.start + 1) % 10 == 0:
                print(f"  {i - args.start + 1}/{args.n}  ({time.perf_counter() - t0:.1f}s)")

    manifest = args.out / "manifest.csv"
    # Merge with an existing manifest so --start can extend a set; same id -> overwritten.
    existing = {}
    if manifest.exists():
        with manifest.open(newline="", encoding="utf-8") as fh:
            existing = {row["id"]: row for row in csv.DictReader(fh)}
    existing.update({row["id"]: row for row in rows})
    with manifest.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=MANIFEST_COLS)
        w.writeheader()
        w.writerows(existing[k] for k in sorted(existing))

    by_split: dict[str, int] = {}
    for row in existing.values():
        by_split[row["split"]] = by_split.get(row["split"], 0) + 1
    print(f"wrote {len(rows)} invoices to {args.out} in {time.perf_counter() - t0:.1f}s; manifest splits: {by_split}")


if __name__ == "__main__":
    main()
