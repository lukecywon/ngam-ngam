import secrets
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session, col, select

from api import schemas
from api.db import create_tables, get_session
from api.models import Bill, BillShare, Group, Member, Settlement, SettlementStatus, now
from api.split import equal_split, suggest_transfers


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(
    title="ngam API",
    version="0.1.0",
    description="Split bills with friends and get paid back. All amounts are integer sen.",
    lifespan=lifespan,
)

DB = Annotated[Session, Depends(get_session)]
bearer = HTTPBearer(description="Token from creating or joining a group")

INVITE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I


def current_member(
    db: DB, creds: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]
) -> Member:
    member = db.exec(select(Member).where(Member.token == creds.credentials)).first()
    if member is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")
    return member


Me = Annotated[Member, Depends(current_member)]


def require_group(me: Member, group_id: int) -> None:
    if me.group_id != group_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Group not found")


def members_of(db: Session, group_id: int) -> list[Member]:
    return list(db.exec(select(Member).where(Member.group_id == group_id).order_by(Member.id)))


def group_out(db: Session, group: Group) -> schemas.GroupOut:
    return schemas.GroupOut(
        id=group.id,
        name=group.name,
        invite_code=group.invite_code,
        members=[schemas.MemberOut(id=m.id, name=m.name) for m in members_of(db, group.id)],
    )


def add_member(db: Session, group: Group, name: str) -> schemas.Session:
    member = Member(group_id=group.id, name=name, token=secrets.token_urlsafe(32))
    db.add(member)
    db.commit()
    db.refresh(member)
    return schemas.Session(
        token=member.token,
        member=schemas.MemberOut(id=member.id, name=member.name),
        group=group_out(db, group),
    )


def new_invite_code(db: Session) -> str:
    while True:
        code = "".join(secrets.choice(INVITE_ALPHABET) for _ in range(6))
        if db.exec(select(Group).where(Group.invite_code == code)).first() is None:
            return code


def bill_out(db: Session, bill: Bill) -> schemas.BillOut:
    shares = db.exec(
        select(BillShare).where(BillShare.bill_id == bill.id).order_by(BillShare.position)
    )
    return schemas.BillOut(
        **bill.model_dump(include={"id", "description", "amount", "payer_id", "created_by_id", "created_at"}),
        shares=[schemas.ShareOut(member_id=s.member_id, amount=s.amount) for s in shares],
    )


def settlement_out(s: Settlement) -> schemas.SettlementOut:
    return schemas.SettlementOut.model_validate(s, from_attributes=True)


# --- Groups ---


@app.post("/groups", status_code=201, tags=["groups"])
def create_group(body: schemas.CreateGroup, db: DB) -> schemas.Session:
    """Create a group and join it as its first member."""
    group = Group(name=body.name, invite_code=new_invite_code(db))
    db.add(group)
    db.commit()
    db.refresh(group)
    return add_member(db, group, body.member_name)


@app.post("/groups/join", tags=["groups"])
def join_group(body: schemas.JoinGroup, db: DB) -> schemas.Session:
    """Join a group by invite code (case-insensitive)."""
    code = body.invite_code.strip().upper()
    group = db.exec(select(Group).where(Group.invite_code == code)).first()
    if group is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invite code not found")
    return add_member(db, group, body.member_name)


@app.get("/me", tags=["groups"])
def get_me(me: Me) -> schemas.MemberOut:
    return schemas.MemberOut(id=me.id, name=me.name)


@app.get("/groups/{group_id}", tags=["groups"])
def get_group(group_id: int, me: Me, db: DB) -> schemas.GroupOut:
    require_group(me, group_id)
    return group_out(db, db.get(Group, group_id))


# --- Bills ---


@app.post("/groups/{group_id}/bills", status_code=201, tags=["bills"])
def create_bill(group_id: int, body: schemas.CreateBill, me: Me, db: DB) -> schemas.BillOut:
    """Add a bill split equally between the participants."""
    require_group(me, group_id)
    member_ids = {m.id for m in members_of(db, group_id)}
    if body.payer_id not in member_ids:
        raise HTTPException(422, "Payer is not in this group")
    if not set(body.participant_ids) <= member_ids:
        raise HTTPException(422, "Every participant must be in this group")
    if len(set(body.participant_ids)) != len(body.participant_ids):
        raise HTTPException(422, "Participants must be unique")

    bill = Bill(
        group_id=group_id,
        description=body.description,
        amount=body.amount,
        payer_id=body.payer_id,
        created_by_id=me.id,
    )
    db.add(bill)
    db.flush()
    shares = equal_split(body.amount, body.participant_ids)
    for position, (member_id, amount) in enumerate(shares.items()):
        db.add(BillShare(bill_id=bill.id, member_id=member_id, position=position, amount=amount))
    db.commit()
    db.refresh(bill)
    return bill_out(db, bill)


@app.get("/groups/{group_id}/bills", tags=["bills"])
def list_bills(group_id: int, me: Me, db: DB) -> list[schemas.BillOut]:
    """Bills in the group, newest first."""
    require_group(me, group_id)
    bills = db.exec(
        select(Bill).where(Bill.group_id == group_id).order_by(col(Bill.id).desc())
    )
    return [bill_out(db, b) for b in bills]


# --- Balances ---


def compute_nets(db: Session, group_id: int) -> dict[int, int]:
    nets = {m.id: 0 for m in members_of(db, group_id)}
    for bill in db.exec(select(Bill).where(Bill.group_id == group_id)):
        nets[bill.payer_id] += bill.amount
    shares = db.exec(
        select(BillShare).join(Bill).where(Bill.group_id == group_id)
    )
    for share in shares:
        nets[share.member_id] -= share.amount
    confirmed = db.exec(
        select(Settlement).where(
            Settlement.group_id == group_id,
            Settlement.status == SettlementStatus.confirmed,
        )
    )
    for s in confirmed:
        nets[s.from_member_id] += s.amount
        nets[s.to_member_id] -= s.amount
    return nets


@app.get("/groups/{group_id}/balances", tags=["balances"])
def get_balances(group_id: int, me: Me, db: DB) -> schemas.BalancesOut:
    """Net balance per member and suggested transfers. Only confirmed settlements count."""
    require_group(me, group_id)
    names = {m.id: m.name for m in members_of(db, group_id)}
    nets = compute_nets(db, group_id)
    return schemas.BalancesOut(
        balances=[
            schemas.MemberBalance(member_id=m, name=names[m], net=n) for m, n in nets.items()
        ],
        transfers=[
            schemas.Transfer(from_member_id=f, to_member_id=t, amount=a)
            for f, t, a in suggest_transfers(nets)
        ],
    )


# --- Settlements ---


@app.post("/groups/{group_id}/settlements", status_code=201, tags=["settlements"])
def create_settlement(
    group_id: int, body: schemas.CreateSettlement, me: Me, db: DB
) -> schemas.SettlementOut:
    """Start paying someone back. The caller is the payer; status starts `pending`."""
    require_group(me, group_id)
    recipient = db.get(Member, body.to_member_id)
    if recipient is None or recipient.group_id != group_id:
        raise HTTPException(422, "Recipient is not in this group")
    if recipient.id == me.id:
        raise HTTPException(422, "Cannot pay yourself")
    s = Settlement(
        group_id=group_id, from_member_id=me.id, to_member_id=recipient.id, amount=body.amount
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return settlement_out(s)


@app.get("/groups/{group_id}/settlements", tags=["settlements"])
def list_settlements(group_id: int, me: Me, db: DB) -> list[schemas.SettlementOut]:
    """Settlements in the group, newest first."""
    require_group(me, group_id)
    rows = db.exec(
        select(Settlement)
        .where(Settlement.group_id == group_id)
        .order_by(col(Settlement.id).desc())
    )
    return [settlement_out(s) for s in rows]


def get_settlement(db: Session, me: Member, settlement_id: int) -> Settlement:
    s = db.get(Settlement, settlement_id)
    if s is None or s.group_id != me.group_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Settlement not found")
    return s


def advance(
    db: Session, s: Settlement, expected: SettlementStatus, new: SettlementStatus
) -> schemas.SettlementOut:
    if s.status != expected:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Settlement is {s.status}, expected {expected}"
        )
    s.status = new
    stamp: datetime = now()
    if new == SettlementStatus.paid:
        s.paid_at = stamp
    else:
        s.confirmed_at = stamp
    db.add(s)
    db.commit()
    db.refresh(s)
    return settlement_out(s)


@app.post("/settlements/{settlement_id}/paid", tags=["settlements"])
def mark_paid(settlement_id: int, me: Me, db: DB) -> schemas.SettlementOut:
    """Payer says "I've paid": pending -> paid."""
    s = get_settlement(db, me, settlement_id)
    if s.from_member_id != me.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the payer can mark this paid")
    return advance(db, s, SettlementStatus.pending, SettlementStatus.paid)


@app.post("/settlements/{settlement_id}/confirm", tags=["settlements"])
def confirm_received(settlement_id: int, me: Me, db: DB) -> schemas.SettlementOut:
    """Recipient says "Confirm received": paid -> confirmed. Only now do balances change."""
    s = get_settlement(db, me, settlement_id)
    if s.to_member_id != me.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the recipient can confirm")
    return advance(db, s, SettlementStatus.paid, SettlementStatus.confirmed)
