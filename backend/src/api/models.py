"""Database tables. Amounts are integer sen."""

from datetime import UTC, datetime
from enum import StrEnum

from sqlmodel import Field, SQLModel


def now() -> datetime:
    return datetime.now(UTC)


class SettlementStatus(StrEnum):
    pending = "pending"
    paid = "paid"
    confirmed = "confirmed"


class Group(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    invite_code: str = Field(unique=True, index=True)
    created_at: datetime = Field(default_factory=now)


class Member(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    group_id: int = Field(foreign_key="group.id", index=True)
    name: str
    token: str = Field(unique=True, index=True)
    created_at: datetime = Field(default_factory=now)


class Bill(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    group_id: int = Field(foreign_key="group.id", index=True)
    description: str
    amount: int
    payer_id: int = Field(foreign_key="member.id")
    created_by_id: int = Field(foreign_key="member.id")
    created_at: datetime = Field(default_factory=now)


class BillShare(SQLModel, table=True):
    bill_id: int = Field(foreign_key="bill.id", primary_key=True)
    member_id: int = Field(foreign_key="member.id", primary_key=True)
    position: int
    amount: int


class Settlement(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    group_id: int = Field(foreign_key="group.id", index=True)
    from_member_id: int = Field(foreign_key="member.id")
    to_member_id: int = Field(foreign_key="member.id")
    amount: int
    status: SettlementStatus = Field(default=SettlementStatus.pending)
    created_at: datetime = Field(default_factory=now)
    paid_at: datetime | None = None
    confirmed_at: datetime | None = None
