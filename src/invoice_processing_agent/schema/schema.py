from datetime import date
from decimal import Decimal
from typing import Generic, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")

# ---- Ground truth (what the generator writes) ----
class LineItemLabel(BaseModel):
    description: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal

class InvoiceLabel(BaseModel):
    invoice_number: str
    issue_date: date
    due_date: date | None
    po_number: str | None
    currency: str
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

# ---- Prediction (what your agent outputs) ----
class Model(BaseModel, Generic[T]):
    value: T | None = None
    confidence: float = Field(default=0.0, ge=0, le=1)

class LineItem(BaseModel):
    description: Model[str]
    quantity: Model[Decimal]
    unit_price: Model[Decimal]
    line_total: Model[Decimal]

class Invoice(BaseModel):
    invoice_number: Model[str]
    issue_date: Model[date]
    due_date: Model[date]
    po_number: Model[str]
    currency: Model[str]
    seller_name: Model[str]
    seller_vat_number: Model[str]
    seller_address: Model[str]
    buyer_name: Model[str]
    buyer_vat_number: Model[str]
    buyer_address: Model[str]
    line_items: list[LineItem]
    subtotal: Model[Decimal]
    vat_rate: Model[Decimal]
    vat_amount: Model[Decimal]
    total: Model[Decimal]