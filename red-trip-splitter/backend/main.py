from datetime import datetime, timezone
from typing import Any, Dict, List
import uuid

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from logic import (
    compute_exact_minimum_settlements,
    compute_member_balances_paise,
    compute_trip_insights,
    from_paise,
    to_paise,
)
from models import (
    BalancesResponse,
    ExpenseCreate,
    InsightsResponse,
    MemberAdd,
    MemberBalance,
    SettlementsResponse,
    TripCreate,
)
from storage import get_trip_by_id, load_trips, upsert_trip

app = FastAPI(
    title="RED – Trip Splitter API",
    description="Group travel expense management and exact minimum-payment settlement API.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _trip_summary(trip: Dict[str, Any]) -> Dict[str, Any]:
    expenses = trip.get("expenses", [])
    total_paise = sum(to_paise(e["amount"]) for e in expenses)
    balances_paise = compute_member_balances_paise(trip)
    net_map = {m: s["net_balance"] for m, s in balances_paise.items()}
    pending = compute_exact_minimum_settlements(trip["id"], net_map)

    if len(expenses) > 0 and len(pending) == 0 and len(trip.get("settlement_payments", [])) > 0:
        computed_status = "Settled"
    else:
        computed_status = trip.get("status", "Active")

    return {
        "id": trip["id"],
        "name": trip["name"],
        "destination": trip["destination"],
        "start_date": trip["start_date"],
        "end_date": trip["end_date"],
        "status": computed_status,
        "members": trip.get("members", []),
        "member_count": len(trip.get("members", [])),
        "expense_count": len(expenses),
        "total_expenditure": from_paise(total_paise),
        "pending_settlement_count": len(pending),
        "created_at": trip.get("created_at", ""),
    }


def _require_trip(trip_id: str) -> Dict[str, Any]:
    trip = get_trip_by_id(trip_id)
    if not trip:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trip '{trip_id}' not found",
        )
    return trip


def _build_balances_response(trip: Dict[str, Any]) -> BalancesResponse:
    stats = compute_member_balances_paise(trip)
    members_order = trip.get("members", [])
    ordered_names = list(members_order) + [m for m in stats.keys() if m not in members_order]

    balances: List[MemberBalance] = []
    sum_net_paise = 0
    for name in ordered_names:
        s = stats[name]
        net_p = s["net_balance"]
        sum_net_paise += net_p
        if net_p > 0:
            bal_status = "receives"
        elif net_p < 0:
            bal_status = "owes"
        else:
            bal_status = "settled"

        balances.append(
            MemberBalance(
                member=name,
                total_paid=from_paise(s["total_paid"]),
                total_share=from_paise(s["total_share"]),
                raw_balance=from_paise(s["raw_balance"]),
                settled_paid=from_paise(s["settled_paid"]),
                settled_received=from_paise(s["settled_received"]),
                net_balance=from_paise(net_p),
                status=bal_status,
            )
        )

    total_expenses_paise = sum(to_paise(e["amount"]) for e in trip.get("expenses", []))
    return BalancesResponse(
        trip_id=trip["id"],
        balances=balances,
        total_expenses=from_paise(total_expenses_paise),
        balance_sum=from_paise(sum_net_paise),
    )


@app.get("/health")
def health_check() -> Dict[str, str]:
    return {"status": "ok", "app": "RED - Trip Splitter"}


@app.get("/trips")
def list_trips() -> Dict[str, Any]:
    trips = load_trips()
    summaries = [_trip_summary(t) for t in trips]
    total_expenses_paise = sum(
        sum(to_paise(e["amount"]) for e in t.get("expenses", [])) for t in trips
    )
    active_count = sum(1 for s in summaries if s["status"] == "Active")
    return {
        "trips": summaries,
        "total_trips": len(summaries),
        "active_trips": active_count,
        "total_expenses_across_trips": from_paise(total_expenses_paise),
    }


@app.post("/trips", status_code=status.HTTP_201_CREATED)
def create_trip(payload: TripCreate) -> Dict[str, Any]:
    if payload.end_date < payload.start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End date cannot be earlier than start date",
        )

    trip_id = f"trip_{uuid.uuid4().hex[:8]}"
    new_trip: Dict[str, Any] = {
        "id": trip_id,
        "name": payload.name,
        "destination": payload.destination,
        "start_date": payload.start_date,
        "end_date": payload.end_date,
        "status": "Active",
        "members": payload.members,
        "expenses": [],
        "settlement_payments": [],
        "created_at": _utc_now_iso(),
    }
    upsert_trip(new_trip)
    return {"trip": _trip_summary(new_trip), "details": new_trip}


@app.get("/trips/{trip_id}")
def get_trip(trip_id: str) -> Dict[str, Any]:
    trip = _require_trip(trip_id)
    summary = _trip_summary(trip)
    balances = _build_balances_response(trip)
    return {
        **trip,
        "status": summary["status"],
        "total_expenditure": summary["total_expenditure"],
        "member_count": summary["member_count"],
        "expense_count": summary["expense_count"],
        "balances": [b.model_dump() for b in balances.balances],
    }


@app.post("/trips/{trip_id}/members", status_code=status.HTTP_201_CREATED)
def add_member(trip_id: str, payload: MemberAdd) -> Dict[str, Any]:
    trip = _require_trip(trip_id)
    existing = trip.get("members", [])
    if any(m.lower() == payload.name.lower() for m in existing):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Member '{payload.name}' already exists in this trip",
        )
    existing.append(payload.name)
    trip["members"] = existing
    upsert_trip(trip)
    return {"trip_id": trip_id, "member": payload.name, "members": existing}


@app.get("/trips/{trip_id}/expenses")
def get_expenses(trip_id: str) -> Dict[str, Any]:
    trip = _require_trip(trip_id)
    expenses = trip.get("expenses", [])
    total_paise = sum(to_paise(e["amount"]) for e in expenses)
    return {
        "trip_id": trip_id,
        "expenses": list(reversed(expenses)),
        "total_expenses": from_paise(total_paise),
        "count": len(expenses),
    }


@app.post("/trips/{trip_id}/expenses", status_code=status.HTTP_201_CREATED)
def add_expense(trip_id: str, payload: ExpenseCreate) -> Dict[str, Any]:
    trip = _require_trip(trip_id)
    members: List[str] = trip.get("members", [])
    if not members:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot add an expense to a trip with no members. Add members first.",
        )

    if payload.paid_by not in members:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payer '{payload.paid_by}' is not a member of this trip",
        )

    if payload.split_type == "equal_all":
        participants = list(members)
    else:
        seen_p = set()
        participants = []
        for p in payload.participants:
            p_clean = p.strip()
            if p_clean not in members:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Participant '{p_clean}' is not a member of this trip",
                )
            if p_clean not in seen_p:
                seen_p.add(p_clean)
                participants.append(p_clean)
        if not participants:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please select at least one participant for selected-member split",
            )

    expense_record = {
        "id": f"exp_{uuid.uuid4().hex[:8]}",
        "description": payload.description,
        "amount": round(payload.amount, 2),
        "paid_by": payload.paid_by,
        "category": payload.category,
        "split_type": payload.split_type,
        "participants": participants,
        "date": payload.date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "created_at": _utc_now_iso(),
    }
    trip.setdefault("expenses", []).append(expense_record)
    trip["status"] = "Active"
    upsert_trip(trip)
    return {"trip_id": trip_id, "expense": expense_record}


@app.get("/trips/{trip_id}/balances", response_model=BalancesResponse)
def get_balances(trip_id: str) -> BalancesResponse:
    trip = _require_trip(trip_id)
    return _build_balances_response(trip)


@app.get("/trips/{trip_id}/settlements", response_model=SettlementsResponse)
def get_settlements(trip_id: str) -> SettlementsResponse:
    trip = _require_trip(trip_id)
    stats = compute_member_balances_paise(trip)
    net_map = {m: s["net_balance"] for m, s in stats.items()}
    pending = compute_exact_minimum_settlements(trip_id, net_map)
    completed = trip.get("settlement_payments", [])
    is_settled = len(pending) == 0 and all(v == 0 for v in net_map.values())
    return SettlementsResponse(
        trip_id=trip_id,
        pending=pending,
        completed=list(reversed(completed)),
        total_pending_transactions=len(pending),
        total_completed_transactions=len(completed),
        is_fully_settled=is_settled,
    )


@app.post("/trips/{trip_id}/settlements/{settlement_id}/pay")
def mark_settlement_paid(trip_id: str, settlement_id: str) -> Dict[str, Any]:
    trip = _require_trip(trip_id)
    stats = compute_member_balances_paise(trip)
    net_map = {m: s["net_balance"] for m, s in stats.items()}
    pending = compute_exact_minimum_settlements(trip_id, net_map)

    target = next((s for s in pending if s["id"] == settlement_id), None)
    if not target:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Settlement transaction is already paid or no longer pending",
        )

    payment_record = {
        "id": f"pay_{uuid.uuid4().hex[:8]}",
        "settlement_id": settlement_id,
        "from_member": target["from_member"],
        "to_member": target["to_member"],
        "amount": target["amount"],
        "paid_at": _utc_now_iso(),
        "status": "paid",
    }
    trip.setdefault("settlement_payments", []).append(payment_record)

    # Recompute status after recording settlement payment
    updated_stats = compute_member_balances_paise(trip)
    updated_net = {m: s["net_balance"] for m, s in updated_stats.items()}
    remaining_pending = compute_exact_minimum_settlements(trip_id, updated_net)
    if len(trip.get("expenses", [])) > 0 and len(remaining_pending) == 0:
        trip["status"] = "Settled"

    upsert_trip(trip)
    return {
        "trip_id": trip_id,
        "payment": payment_record,
        "remaining_pending": remaining_pending,
        "balances": _build_balances_response(trip).model_dump(),
    }


@app.get("/trips/{trip_id}/insights", response_model=InsightsResponse)
def get_insights(trip_id: str) -> InsightsResponse:
    trip = _require_trip(trip_id)
    data = compute_trip_insights(trip)
    return InsightsResponse(**data)
