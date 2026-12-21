"""InvoiceLabel + RenderSpec -> HTML (Jinja2) -> PDF (Chromium) -> PNG (PyMuPDF).

Chromium is used because it does Arabic shaping + bidi correctly; most Python PDF
libs don't. Fonts are bundled in generator/fonts and inlined as data URIs, so the
output doesn't depend on what's installed on the machine.
"""

from __future__ import annotations

import base64
from datetime import date
from decimal import Decimal
from pathlib import Path

import pymupdf
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from PIL import Image
from playwright.sync_api import sync_playwright

from generator.sample import RenderSpec
from invoice_processing_agent.schema.schema import InvoiceLabel
from generator.zatca_qr import encode_tlv, qr_png_data_uri

HERE = Path(__file__).parent
FONTS = HERE / "fonts"

DATE_FORMATS = {
    "iso": "%Y-%m-%d",
    "dmy_slash": "%d/%m/%Y",
    "dmy_dash": "%d-%m-%Y",
    "dmy_dot": "%d.%m.%Y",
    "d_mon_y": "%d %b %Y",
    "mon_d_y": "%B %d, %Y",
}

_ARABIC_INDIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
AR_THOUSANDS, AR_DECIMAL, AR_PERCENT = "٬", "٫", "٪"  # ٬ ٫ ٪

TEXT = {
    "en": {
        "title": "TAX INVOICE",
        "invoice_no": "Invoice No.",
        "issue_date": "Invoice Date",
        "due_date": "Due Date",
        "po": "PO Number",
        "seller": "From",
        "buyer": "Bill To",
        "vat_no": "VAT No.",
        "no": "#",
        "desc": "Description",
        "qty": "Qty",
        "unit_price": "Unit Price",
        "amount": "Amount",
        "subtotal": "Subtotal",
        "vat": "VAT",
        "total": "Total Amount Due",
        "thanks": "Thank you for your business.",
    },
    "ar": {
        "title": "فاتورة ضريبية",
        "invoice_no": "رقم الفاتورة",
        "issue_date": "تاريخ الفاتورة",
        "due_date": "تاريخ الاستحقاق",
        "po": "رقم أمر الشراء",
        "seller": "المورد",
        "buyer": "العميل",
        "vat_no": "الرقم الضريبي",
        "no": "م",
        "desc": "الوصف",
        "qty": "الكمية",
        "unit_price": "سعر الوحدة",
        "amount": "المبلغ",
        "subtotal": "المجموع قبل الضريبة",
        "vat": "ضريبة القيمة المضافة",
        "total": "الإجمالي شامل الضريبة",
        "thanks": "شكراً لتعاملكم معنا",
    },
}


class Fmt:
    """Formatting helpers exposed to templates as `f`. Labels never go through these."""

    def __init__(self, spec: RenderSpec):
        self.spec = spec
        self.arabic_digits = spec.digits == "arabic_indic"

    def _digits(self, s: str) -> str:
        return s.translate(_ARABIC_INDIC) if self.arabic_digits else s

    def num(self, d: Decimal, places: int = 2) -> str:
        s = f"{d:,.{places}f}" if self.spec.thousands_sep else f"{d:.{places}f}"
        if self.arabic_digits:
            s = s.replace(",", "\0").replace(".", AR_DECIMAL).replace("\0", AR_THOUSANDS)
        return self._digits(s)

    def money(self, d: Decimal) -> str:
        return self.num(d, 2)

    def qty(self, d: Decimal) -> str:
        n = d.normalize()
        places = max(0, -n.as_tuple().exponent)
        return self.num(d, places)

    def pct(self, rate: Decimal) -> str:
        s = f"{(rate * 100).normalize():f}"
        return self._digits(s) + (AR_PERCENT if self.arabic_digits else "%")

    def date(self, d: date | None) -> str:
        if d is None:
            return ""
        return self._digits(d.strftime(DATE_FORMATS[self.spec.date_fmt]))


def _font_face_css() -> str:
    def face(family: str, file: str, weight: str) -> str:
        b64 = base64.b64encode((FONTS / file).read_bytes()).decode("ascii")
        return (
            f"@font-face{{font-family:'{family}';font-weight:{weight};"
            f"src:url(data:font/ttf;base64,{b64}) format('truetype');}}"
        )

    return "\n".join(
        [
            face("Amiri", "Amiri-Regular.ttf", "400"),
            face("Amiri", "Amiri-Bold.ttf", "700"),
            face("Noto Naskh Arabic", "NotoNaskhArabic.ttf", "100 900"),
        ]
    )


class Renderer:
    """Holds one Chromium instance for the whole run. Use as a context manager."""

    def __init__(self, dpi: int = 200):
        self.dpi = dpi
        self.env = Environment(
            loader=FileSystemLoader(HERE / "layouts"),
            autoescape=True,
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self.font_css = _font_face_css()

    def __enter__(self) -> Renderer:
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch()
        self._page = self._browser.new_page()
        return self

    def __exit__(self, *exc) -> None:
        self._browser.close()
        self._pw.stop()

    def html(self, label: InvoiceLabel, spec: RenderSpec) -> str:
        qr_uri = None
        if spec.has_qr:
            assert spec.qr_timestamp is not None
            payload = encode_tlv(
                label.seller_name, label.seller_vat_number, spec.qr_timestamp, label.total, label.vat_amount
            )
            qr_uri = qr_png_data_uri(payload)
        tmpl = self.env.get_template(f"{spec.layout}.html")
        return tmpl.render(
            inv=label,
            spec=spec,
            f=Fmt(spec),
            T=TEXT[spec.lang],
            EN=TEXT["en"],
            AR=TEXT["ar"],
            qr=qr_uri,
            font_css=self.font_css,
        )

    def pdf(self, html: str) -> bytes:
        self._page.set_content(html, wait_until="load")
        self._page.evaluate("document.fonts.ready.then(() => true)")
        return self._page.pdf(
            format="A4", print_background=True, margin={"top": "0", "bottom": "0", "left": "0", "right": "0"}
        )

    def png(self, pdf_bytes: bytes) -> Image.Image:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        if doc.page_count != 1:
            raise ValueError(f"invoice rendered to {doc.page_count} pages; layouts must fit one A4 page")
        pix = doc[0].get_pixmap(dpi=self.dpi, alpha=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
