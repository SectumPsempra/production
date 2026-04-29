"""
Pydantic schemas for API validation. These are the shapes used at the
API boundary — distinct from the DB model dataclasses.
"""
from pydantic import BaseModel, Field, field_validator
from decimal import Decimal
from datetime import datetime, date
from typing import Any
import uuid


# ─── User ───────────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    clerk_user_id: str
    display_name: str
    years_until_retirement: int = Field(default=20, ge=0, le=60)
    target_retirement_income: Decimal = Field(default=Decimal("80000.00"), ge=0)
    asset_class_targets: dict[str, float] = Field(default_factory=lambda: {
        "stocks": 70.0, "bonds": 20.0, "real_estate": 5.0, "commodities": 5.0
    })
    region_targets: dict[str, float] = Field(default_factory=lambda: {
        "north_america": 60.0, "europe": 20.0, "asia": 15.0, "other": 5.0
    })

    @field_validator("asset_class_targets", "region_targets")
    @classmethod
    def must_sum_to_100(cls, v: dict) -> dict:
        total = sum(v.values())
        if not (99.0 <= total <= 101.0):
            raise ValueError(f"Allocation percentages must sum to 100, got {total}")
        return v


class UserUpdate(BaseModel):
    display_name: str | None = None
    years_until_retirement: int | None = Field(default=None, ge=0, le=60)
    target_retirement_income: Decimal | None = Field(default=None, ge=0)
    asset_class_targets: dict[str, float] | None = None
    region_targets: dict[str, float] | None = None


class UserResponse(BaseModel):
    clerk_user_id: str
    display_name: str
    years_until_retirement: int
    target_retirement_income: Decimal
    asset_class_targets: dict[str, float]
    region_targets: dict[str, float]
    created_at: datetime | None = None


# ─── Instrument ─────────────────────────────────────────────────────────────

class InstrumentResponse(BaseModel):
    symbol: str
    name: str
    instrument_type: str
    current_price: Decimal | None = None
    allocation_regions: dict[str, float]
    allocation_sectors: dict[str, float]
    allocation_asset_class: dict[str, float]


# ─── Account ─────────────────────────────────────────────────────────────────

class AccountCreate(BaseModel):
    account_name: str = Field(min_length=1, max_length=255)
    account_purpose: str | None = None
    cash_balance: Decimal = Field(default=Decimal("0.00"), ge=0)
    cash_interest: Decimal = Field(default=Decimal("0.05"), ge=0, le=1)


class AccountUpdate(BaseModel):
    account_name: str | None = Field(default=None, min_length=1, max_length=255)
    account_purpose: str | None = None
    cash_balance: Decimal | None = Field(default=None, ge=0)
    cash_interest: Decimal | None = Field(default=None, ge=0, le=1)


class AccountResponse(BaseModel):
    id: uuid.UUID
    clerk_user_id: str
    account_name: str
    account_purpose: str | None
    cash_balance: Decimal
    cash_interest: Decimal
    created_at: datetime | None = None
    positions: list["PositionResponse"] = []


# ─── Position ────────────────────────────────────────────────────────────────

class PositionCreate(BaseModel):
    account_id: uuid.UUID
    symbol: str = Field(min_length=1, max_length=20)
    quantity: Decimal = Field(ge=0)
    as_of_date: date | None = None


class PositionUpdate(BaseModel):
    quantity: Decimal | None = Field(default=None, ge=0)
    as_of_date: date | None = None


class PositionResponse(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    symbol: str
    quantity: Decimal
    as_of_date: date | None
    instrument: InstrumentResponse | None = None


AccountResponse.model_rebuild()


# ─── Job ─────────────────────────────────────────────────────────────────────

class JobCreate(BaseModel):
    clerk_user_id: str
    job_type: str = "portfolio_analysis"


class JobResponse(BaseModel):
    id: uuid.UUID
    clerk_user_id: str
    job_type: str
    status: str
    report_payload: dict | None = None
    charts_payload: dict | None = None
    retirement_payload: dict | None = None
    summary_payload: dict | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime | None = None


# ─── Knowledge Base ──────────────────────────────────────────────────────────

class KnowledgeEntryCreate(BaseModel):
    content: str
    topic: str | None = None
    source_url: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
