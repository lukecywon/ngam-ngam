"""Request and response models. This is the contract with the Android app:
change deliberately and re-export docs/openapi.json (scripts/export_openapi.py).

All amounts are integer sen (RM 12.34 = 1234).
"""

from datetime import datetime

from pydantic import BaseModel, Field

from api.models import SettlementStatus

Name = Field(min_length=1, max_length=50)


class CreateGroup(BaseModel):
    name: str = Name
    member_name: str = Field(min_length=1, max_length=50, description="Your display name")


class JoinGroup(BaseModel):
    invite_code: str = Field(min_length=1, max_length=20)
    member_name: str = Field(min_length=1, max_length=50, description="Your display name")


class MemberOut(BaseModel):
    id: int
    name: str


class GroupOut(BaseModel):
    id: int
    name: str
    invite_code: str
    members: list[MemberOut]


class Session(BaseModel):
    """Returned on create/join. Send `token` as `Authorization: Bearer <token>`."""

    token: str
    member: MemberOut
    group: GroupOut


class CreateBill(BaseModel):
    description: str = Field(min_length=1, max_length=100)
    amount: int = Field(gt=0, description="Bill total in sen")
    payer_id: int = Field(description="Member who paid the bill")
    participant_ids: list[int] = Field(
        min_length=1,
        description="Members sharing the bill, in order. Leftover sen go to the first ones.",
    )


class ShareOut(BaseModel):
    member_id: int
    amount: int


class BillOut(BaseModel):
    id: int
    description: str
    amount: int
    payer_id: int
    created_by_id: int
    created_at: datetime
    shares: list[ShareOut]


class MemberBalance(BaseModel):
    member_id: int
    name: str
    net: int = Field(description="Positive = is owed money, negative = owes money")


class Transfer(BaseModel):
    from_member_id: int
    to_member_id: int
    amount: int


class BalancesOut(BaseModel):
    balances: list[MemberBalance]
    transfers: list[Transfer] = Field(description="Suggested payments to settle up")


class CreateSettlement(BaseModel):
    to_member_id: int = Field(description="Recipient. The caller is the payer.")
    amount: int = Field(gt=0, description="Amount in sen")


class SettlementOut(BaseModel):
    id: int
    from_member_id: int
    to_member_id: int
    amount: int
    status: SettlementStatus
    created_at: datetime
    paid_at: datetime | None
    confirmed_at: datetime | None
