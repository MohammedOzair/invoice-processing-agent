# Synthetic invoice generator

Makes fake Saudi supplier invoices (English, Arabic, bilingual) **together with their answer key**,
so the extraction agent can be scored field by field.

It picks the data first, then draws an invoice showing it, so the ground truth is always exact.

```
sample.py              render.py                                   noise.py
random data   ──►  HTML (Jinja2) ──► PDF (Chromium) ──► PNG  ──►  scan / photo damage
(InvoiceLabel        + ZATCA QR (zatca_qr.py)          (clean)      (noisy)
 + RenderSpec)
      └──► labels/{id}.json  (the answer key)
```

## Setup (once)

From the repo root:

```bash
uv sync                               # installs pydantic + the "generator" dependency group
uv run playwright install chromium    # downloads the headless browser used to print PDFs
```

## Run

```bash
uv run python -m generator.build --n 20
```

Output goes to `data/synthetic/` (git-ignored). 20 invoices take a few seconds.

| Option          | Default          | Meaning                                                                 |
|-----------------|------------------|-------------------------------------------------------------------------|
| `--n`           | `20`             | how many invoices to make                                               |
| `--seed`        | `42`             | change it to get a completely different dataset                         |
| `--start`       | `0`              | first index; use it to **extend** a set (`--start 20 --n 80` adds 20–99)|
| `--out`         | `data/synthetic` | output folder                                                           |
| `--dpi`         | `200`            | image resolution                                                        |
| `--val-layouts` | `compact`        | comma-separated layouts that go to val                                  |
| `--test-layouts`| `bilingual`      | comma-separated layouts that go to test (every other layout is train)   |

Examples:

```bash
uv run python -m generator.build --n 500                    # a real dataset
uv run python -m generator.build --start 500 --n 500        # grow it to 1000 without redoing 0–499
uv run python -m generator.build --n 5 --out /tmp/peek      # quick look, somewhere throwaway
```

## Output

```
data/synthetic/
  labels/inv_00007.json        ground truth (InvoiceLabel): the answer key
  images/inv_00007.png         noisy image: the model input
  images_clean/inv_00007.png   same render without noise: separates layout errors from noise errors
  pdfs/inv_00007.pdf           vector PDF: has a text layer, so don't give it to OCR (that's cheating)
  meta/inv_00007.json          RenderSpec + noise parameters, for slicing eval results
  manifest.csv                 one row per invoice: id, layout, lang, has_qr, noise, split, ...
```

## Key ideas

- **Data vs. presentation.** `InvoiceLabel` is *what* the invoice says; `RenderSpec` is *how* it's
  printed (layout, Arabic-Indic vs Latin digits, date format, thousands separator, font, QR or not).
  The label never depends on the spec: `2025-03-14` is the label whether it is printed as
  `14/03/2025` or `١٤/٠٣/٢٠٢٥`.
- **Correct by construction.** Money is `Decimal`, rounded half-up to 0.01, computed bottom-up:
  `line_total = qty × price`, `subtotal = Σ line_total`, `vat = subtotal × 15%`, `total = subtotal + vat`.
- **Missing fields are real.** Due date (20%), PO number (15%), buyer VAT number (30%) and the QR (20%) are
  sometimes absent. The extractor should return `None`, not guess.
- **Deterministic.** Invoice `i` uses `Random(f"{seed}:{i}")`, so `inv_00007` is identical whether you
  build 20 or 2000.
- **Split by layout.** Each layout belongs to exactly one split (see below), so val and test both
  measure performance on invoice designs never seen in training.

## Layouts and splits

| Layout       | Data language | Default split | Look                                                                 |
|--------------|---------------|---------------|----------------------------------------------------------------------|
| `en_classic` | English       | train         | navy header bar, meta table top-right, numbered item table           |
| `en_modern`  | English       | train         | minimal; values above labels, amount due at the top, "Rate"/"Net Amount" wording |
| `ar_rtl`     | Arabic        | train         | RTL, centred seller box, numbered bordered table                     |
| `ar_boxed`   | Arabic        | train         | RTL form: every field in a labelled box, QR in header, totals as 3 boxes |
| `compact`    | EN or AR      | **val**       | receipt-style narrow column; each item is "description / qty x price ... total" |
| `bilingual`  | EN or AR      | **test**      | every heading in English and Arabic side by side                     |

Layouts are picked with equal odds, so with the defaults about 4/6 of invoices are train, 1/6 val and
1/6 test (`--n 500` gives 346 / 75 / 79).

Why val gets its own layout: you tune on val (prompts, OCR engine, confidence thresholds). If val
only had train layouts its scores would be optimistic, and you'd tune toward things that don't
transfer to new suppliers' designs. Why test is separate from val: anything you tune on val slowly
adapts to it, so test has to be a layout no decision was ever made on. Look at test at milestones only.

The `split` column in `manifest.csv` is fixed when an invoice is written. If you change the split
flags, regenerate the whole set rather than extending it with `--start`.

## Files

| File            | What it does                                                                          |
|-----------------|---------------------------------------------------------------------------------------|
| `build.py`      | CLI entry point; loops over invoices, assigns splits, writes files and `manifest.csv`  |
| `sample.py`     | samples the invoice data (`InvoiceLabel`) and style (`RenderSpec`); EN/AR vocabularies |
| `render.py`     | Jinja2 → HTML, Chromium (Playwright) → PDF, PyMuPDF → PNG; number/date formatting      |
| `zatca_qr.py`   | ZATCA Phase-1 QR: TLV-encodes seller, VAT no., timestamp, total, VAT → Base64 → QR     |
| `noise.py`      | contrast, shadow, rotation, blur, sensor noise, JPEG: light/heavy presets              |
| `layouts/*.html`| one Jinja2 template per layout (see the table above)                                   |
| `fonts/`        | Amiri and Noto Naskh Arabic (OFL), inlined so output doesn't depend on installed fonts  |

The schema lives in `src/invoice_processing_agent/schema/schema.py`. The generator needs
`InvoiceLabel` and `LineItemLabel` there with plain (not `Model[...]`) values, using the same field names
the prediction `Invoice` uses.

## Adding a layout

1. Add `generator/layouts/<name>.html`. It gets `inv` (label), `spec`, `f` (formatters: `f.money`,
   `f.qty`, `f.date`, `f.pct`), `T` (headings in the data language), `EN`, `AR`, `qr` (data URI or
   `None`) and `font_css` (include it with `{{ font_css | safe }}`).
2. Add `<name>` to `Layout`, `LAYOUTS` and `LAYOUT_LANGS` in `sample.py`.
3. Always print values through `f.*` so digit and date styles apply. In RTL pages wrap numbers,
   dates and codes in a `dir: ltr` span (see `ar_boxed.html`).
4. Vary what real invoices vary: where blocks sit, column order, wording, borders. A recolour teaches nothing.
5. It must fit on one A4 page with 15 line items, the longest descriptions and large amounts;
   `render.png` raises an error otherwise and the build stops. Test the worst case in both languages.
6. Decide its split: train by default, or add it to `--val-layouts` / `--test-layouts` (or their defaults
   in `build.py`). Adding a layout changes every invoice's random draws, so regenerate the set.
7. In a template, don't name a dict key `items`, `keys`, `values` or `get`: `L.items` returns the
   dict method, not your key.

## Troubleshooting

- **`Executable doesn't exist ... chromium`**: run `uv run playwright install chromium`.
- **`ValidationError for LineItemLabel / InvoiceLabel`**: the schema doesn't match what `sample.py`
  passes (field names, or `Model[...]` wrappers on the label classes).
- **`invoice rendered to 2 pages`**: a layout is too tall; reduce font size or padding.
- **Changed a template or sampler and want old ids to stay identical?** You can't: any change to the
  order of `rng` calls changes every invoice after that point. Regenerate the whole set.
