"""
Dataclass-based models that map directly to database rows.
These represent the database layer, not the API layer.
"""
from dataclasses import dataclass, field
from datetime import datetime, date
from decimal import Decimal
from typing import Any
import uuid


@dataclass
class User:
    clerk_user_id: str
    display_name: str
    years_until_retirement: int = 20
    target_retirement_income: Decimal = Decimal("80000.00")
    asset_class_targets: dict = field(default_factory=lambda: {
        "stocks": 70, "bonds": 20, "real_estate": 5, "commodities": 5
    })
    region_targets: dict = field(default_factory=lambda: {
        "north_america": 60, "europe": 20, "asia": 15, "other": 5
    })
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @classmethod
    def from_record(cls, row: Any) -> "User":
        return cls(
            clerk_user_id=row["clerk_user_id"],
            display_name=row["display_name"],
            years_until_retirement=row["years_until_retirement"],
            target_retirement_income=row["target_retirement_income"],
            asset_class_targets=dict(row["asset_class_targets"]),
            region_targets=dict(row["region_targets"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


@dataclass
class Instrument:
    symbol: str
    name: str
    instrument_type: str = "etf"
    current_price: Decimal | None = None
    allocation_regions: dict = field(default_factory=dict)
    allocation_sectors: dict = field(default_factory=dict)
    allocation_asset_class: dict = field(default_factory=dict)
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @classmethod
    def from_record(cls, row: Any) -> "Instrument":
        return cls(
            symbol=row["symbol"],
            name=row["name"],
            instrument_type=row["instrument_type"],
            current_price=row["current_price"],
            allocation_regions=dict(row["allocation_regions"] or {}),
            allocation_sectors=dict(row["allocation_sectors"] or {}),
            allocation_asset_class=dict(row["allocation_asset_class"] or {}),
        )


@dataclass
class Account:
    id: uuid.UUID
    clerk_user_id: str
    account_name: str
    account_purpose: str | None = None
    cash_balance: Decimal = Decimal("0.00")
    cash_interest: Decimal = Decimal("0.05")
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @classmethod
    def from_record(cls, row: Any) -> "Account":
        return cls(
            id=row["id"],
            clerk_user_id=row["clerk_user_id"],
            account_name=row["account_name"],
            account_purpose=row["account_purpose"],
            cash_balance=row["cash_balance"],
            cash_interest=row["cash_interest"],
        )


@dataclass
class Position:
    id: uuid.UUID
    account_id: uuid.UUID
    symbol: str
    quantity: Decimal = Decimal("0")
    as_of_date: date | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @classmethod
    def from_record(cls, row: Any) -> "Position":
        return cls(
            id=row["id"],
            account_id=row["account_id"],
            symbol=row["symbol"],
            quantity=row["quantity"],
            as_of_date=row["as_of_date"],
        )


@dataclass
class Job:
    id: uuid.UUID
    clerk_user_id: str
    job_type: str = "portfolio_analysis"
    status: str = "pending"
    request_payload: dict | None = None
    report_payload: dict | None = None
    charts_payload: dict | None = None
    retirement_payload: dict | None = None
    summary_payload: dict | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime | None = None

    @classmethod
    def from_record(cls, row: Any) -> "Job":
        return cls(
            id=row["id"],
            clerk_user_id=row["clerk_user_id"],
            job_type=row["job_type"],
            status=row["status"],
            request_payload=dict(row["request_payload"]) if row["request_payload"] else None,
            report_payload=dict(row["report_payload"]) if row["report_payload"] else None,
            charts_payload=dict(row["charts_payload"]) if row["charts_payload"] else None,
            retirement_payload=dict(row["retirement_payload"]) if row["retirement_payload"] else None,
            summary_payload=dict(row["summary_payload"]) if row["summary_payload"] else None,
            error_message=row["error_message"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
            created_at=row["created_at"],
        )


@dataclass
class KnowledgeEntry:
    id: uuid.UUID
    content: str
    topic: str | None = None
    source_url: str | None = None
    embedding: list[float] | None = None
    metadata: dict = field(default_factory=dict)
    created_at: datetime | None = None
