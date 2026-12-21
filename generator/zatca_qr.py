"""ZATCA Phase-1 QR payload: TLV (tag, length, value) bytes, Base64-encoded.

Tags:
  1 seller name          (UTF-8)
  2 seller VAT number
  3 timestamp            ISO 8601, e.g. 2025-03-14T10:22:05Z
  4 invoice total incl. VAT, e.g. "1150.00"
  5 VAT total,           e.g. "150.00"

Each record is 1 byte tag, 1 byte length (of the UTF-8 value in BYTES, not chars —
Arabic is 2 bytes/char), then the value. Concatenate, Base64. That string is the QR content.

Decoding + cross-checking is a validator, so it lives with your validators, not here.
Use `encode_tlv` to round-trip test your decoder.
"""

from __future__ import annotations

import base64
import io
from datetime import datetime
from decimal import Decimal

import qrcode


def encode_tlv(
    seller_name: str,
    vat_number: str,
    timestamp: datetime,
    total: Decimal,
    vat_amount: Decimal,
) -> str:
    fields = [
        seller_name,
        vat_number,
        timestamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
        f"{total:.2f}",
        f"{vat_amount:.2f}",
    ]
    out = bytearray()
    for tag, value in enumerate(fields, start=1):
        b = value.encode("utf-8")
        if len(b) > 255:
            raise ValueError(f"TLV tag {tag} value is {len(b)} bytes; max 255")
        out += bytes([tag, len(b)]) + b
    return base64.b64encode(bytes(out)).decode("ascii")


def qr_png_data_uri(payload: str, box_size: int = 4) -> str:
    """Render the payload as a QR and return a data: URI for embedding in HTML."""
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=box_size, border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    buf = io.BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
