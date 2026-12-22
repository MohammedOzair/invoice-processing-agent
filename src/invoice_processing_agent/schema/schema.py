from pydantic import BaseModel, Field
from datetime import date, datetime, time, timedelta
from typing import Generic, TypeVar

T = TypeVar('T')

Class Model(BaseModel, Generic[T]):
    Value: T | None
    confidence: float = Field(..., ge=0, le=1) # Confidence score between 0 and 1, ... makes it required

Class invoice_schema(BaseModel):
    date: Model[datetime]
    due_date: Model[datetime]
    invoice_number: Model[str]
    description_json: Model[dict]
    unit_price: Model[float]
    quantity_json: Model[float]
    amount_json: Model[dict]
    total_amount: Model[float]
    vat_rate: Model[float]
    vat_amount: Model[float]
    net_amount: Model[float]
    bill_to_address_json: Model[dict]

