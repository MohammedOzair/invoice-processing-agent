"""Invoice schemas.

Two shapes of the same invoice:

  InvoiceLabel  ground truth. Plain values, no confidence. Written by the generator
                (labels/{id}.json) and by reviewer corrections (→ P9 training data).
  Invoice       a prediction. Every field is Extracted[T] = (value, confidence).
                Routing: any field below its threshold → review queue.

Rules:
  - Money is Decimal, never float. JSON serialises Decimal as a string ("1150.00").
  - value=None means "not found on the document", which is different from low confidence.
  - Field names are identical across the two shapes, so eval can compare
    label.<name> with pred.<name>.value field by field.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


# --------------------------------------------------------------------------- #
# Ground truth
# --------------------------------------------------------------------------- #
class LineItemLabel(BaseModel):
    description: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal  # excl. VAT


class InvoiceLabel(BaseModel):
    invoice_number: str
    issue_date: date
    due_date: date | None
    po_number: str | None
    currency: str  # ISO 4217
    seller_name: str
    seller_vat_number: str
    seller_address: str
    buyer_name: str
    buyer_vat_number: str | None
    buyer_address: str
    line_items: list[LineItemLabel]
    subtotal: Decimal
    vat_rate: Decimal
    vat_amount: Decimal
    total: Decimal


# --------------------------------------------------------------------------- #
# Prediction
# --------------------------------------------------------------------------- #
class Extracted(BaseModel, Generic[T]):
    """One extracted field. Named to avoid clashing with pydantic.Field."""

    value: T | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class LineItem(BaseModel):
    description: Extracted[str]
    quantity: Extracted[Decimal]
    unit_price: Extracted[Decimal]
    line_total: Extracted[Decimal]


class Invoice(BaseModel):
    invoice_number: Extracted[str]
    issue_date: Extracted[date]
    due_date: Extracted[date]
    po_number: Extracted[str]
    currency: Extracted[str]
    seller_name: Extracted[str]
    seller_vat_number: Extracted[str]
    seller_address: Extracted[str]
    buyer_name: Extracted[str]
    buyer_vat_number: Extracted[str]
    buyer_address: Extracted[str]
    line_items: list[LineItem]
    subtotal: Extracted[Decimal]
    vat_rate: Extracted[Decimal]
    vat_amount: Extracted[Decimal]
    total: Extracted[Decimal]

    def fields(self) -> Iterator[tuple[str, Extracted]]:
        """Yield (path, field) for every leaf, e.g. ("line_items[2].unit_price", ...)."""
        for name in type(self).model_fields:
            attr = getattr(self, name)
            if isinstance(attr, Extracted):
                yield name, attr
        for i, item in enumerate(self.line_items):
            for name in LineItem.model_fields:
                yield f"line_items[{i}].{name}", getattr(item, name)
