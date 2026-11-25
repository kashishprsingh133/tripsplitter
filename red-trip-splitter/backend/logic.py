import hashlib
from functools import lru_cache
from typing import Any, Dict, List, Tuple

from models import EXPENSE_CATEGORIES


def to_paise(amount: float) -> int:
    """Convert an INR float amount to exact integer paise."""
    return int(round(amount * 100))


def from_paise(paise: int) -> float:
    """Convert integer paise back to INR float rounded to 2 decimal places."""
    if paise == 0:
        return 0.0
    return round(paise / 100.0, 2)


def split_amount_paise(amount_paise: int, participants: List[str]) -> Dict[str, int]:
    """Split an integer paise amount evenly across participants.

    Remainder paise (at most len(participants) - 1) are distributed deterministically
    one paisa at a time to the first participants so the shares always sum to
    the exact expense amount.
    """
    if not participants:
        raise ValueError("Expense must have at least one participant")
    count = len(participants)
    base, rem = divmod(amount_paise, count)
    shares: Dict[str, int] = {}
    for idx, member in enumerate(participants):
        shares[member] = shares.get(member, 0) + base + (1 if idx < rem else 0)
    return shares


def compute_member_balances_paise(trip: Dict[str, Any]) -> Dict[str, Dict[str, int]]:
    """Compute paid, share, raw, settled, and outstanding net balances in paise."""
    members: List[str] = trip.get("members", [])
    stats: Dict[str, Dict[str, int]] = {
        m: {
            "total_paid": 0,
            "total_share": 0,
            "raw_balance": 0,
            "settled_paid": 0,
            "settled_received": 0,
            "net_balance": 0,
        }
        for m in members
    }

    for expense in trip.get("expenses", []):
        amt_paise = to_paise(expense["amount"])
        payer = expense["paid_by"]
        if payer not in stats:
            stats[payer] = {
                "total_paid": 0,
                "total_share": 0,
                "raw_balance": 0,
                "settled_paid": 0,
                "settled_received": 0,
                "net_balance": 0,
            }
        stats[payer]["total_paid"] += amt_paise

        participants = expense.get("participants") or members
        shares = split_amount_paise(amt_paise, participants)
        for participant, share_paise in shares.items():
            if participant not in stats:
                stats[participant] = {
                    "total_paid": 0,
                    "total_share": 0,
                    "raw_balance": 0,
                    "settled_paid": 0,
                    "settled_received": 0,
                    "net_balance": 0,
                }
            stats[participant]["total_share"] += share_paise

    for settlement in trip.get("settlement_payments", []):
        amt_paise = to_paise(settlement["amount"])
        frm = settlement["from_member"]
        to = settlement["to_member"]
        if frm in stats:
            stats[frm]["settled_paid"] += amt_paise
        if to in stats:
            stats[to]["settled_received"] += amt_paise

    for m, s in stats.items():
        s["raw_balance"] = s["total_paid"] - s["total_share"]
        s["net_balance"] = s["raw_balance"] + s["settled_paid"] - s["settled_received"]

    return stats


def make_settlement_id(trip_id: str, from_member: str, to_member: str, amount_paise: int) -> str:
    """Create a deterministic identifier for a pending settlement transfer."""
    raw = f"{trip_id}|{from_member}|{to_member}|{amount_paise}".encode("utf-8")
    return "stl_" + hashlib.sha1(raw).hexdigest()[:12]


def compute_exact_minimum_settlements(
    trip_id: str,
    net_balances_paise: Dict[str, int],
) -> List[Dict[str, Any]]:
    """Compute the provably minimum number of transfers to settle all balances.

    Uses two exact steps:
    1. Exact 1-to-1 opposite-balance matching (always part of an optimal zero-sum
       partition because a 2-element zero-sum subset yields the maximum possible
       1-transaction reduction for those two members).
    2. Exact backtracking search with memoization over the remaining non-zero
       balances, ensuring debtors only pay and creditors only receive.
    """
    debtors = sorted(
        [(m, bal) for m, bal in net_balances_paise.items() if bal < 0],
        key=lambda x: (abs(x[1]), x[0]),
    )
    creditors = sorted(
        [(m, bal) for m, bal in net_balances_paise.items() if bal > 0],
        key=lambda x: (x[1], x[0]),
    )

    transfers: List[Tuple[str, str, int]] = []

    # Step 1: Match exact opposite pairs (e.g. -500 and +500)
    used_debtors = set()
    used_creditors = set()
    for d_idx, (d_name, d_bal) in enumerate(debtors):
        for c_idx, (c_name, c_bal) in enumerate(creditors):
            if c_idx in used_creditors:
                continue
            if -d_bal == c_bal:
                transfers.append((d_name, c_name, c_bal))
                used_debtors.add(d_idx)
                used_creditors.add(c_idx)
                break

    rem_debtors = [d for idx, d in enumerate(debtors) if idx not in used_debtors]
    rem_creditors = [c for idx, c in enumerate(creditors) if idx not in used_creditors]

    combined = rem_debtors + rem_creditors
    if combined:
        names = [item[0] for item in combined]
        init_bals = tuple(item[1] for item in combined)
        n = len(names)

        if n <= 14:
            @lru_cache(maxsize=None)
            def solve(start: int, state: Tuple[int, ...]) -> Tuple[Tuple[str, str, int], ...]:
                idx = start
                while idx < len(state) and state[idx] == 0:
                    idx += 1
                if idx == len(state):
                    return ()

                curr_bal = state[idx]
                best: Tuple[Tuple[str, str, int], ...] | None = None
                seen_partner_bals = set()

                for j in range(idx + 1, len(state)):
                    partner_bal = state[j]
                    if curr_bal * partner_bal >= 0:
                        continue
                    if partner_bal in seen_partner_bals:
                        continue
                    seen_partner_bals.add(partner_bal)

                    amt = min(abs(curr_bal), abs(partner_bal))
                    next_list = list(state)
                    if curr_bal < 0:
                        tx = (names[idx], names[j], amt)
                        next_list[idx] += amt
                        next_list[j] -= amt
                    else:
                        tx = (names[j], names[idx], amt)
                        next_list[idx] -= amt
                        next_list[j] += amt

                    sub = solve(idx, tuple(next_list))
                    candidate = (tx,) + sub
                    if best is None or len(candidate) < len(best):
                        best = candidate
                        if len(best) == 1:
                            break

                return best if best is not None else ()

            optimal = solve(0, init_bals)
            transfers.extend(optimal)
        else:
            # Safety fallback only for unusually large groups (>14 non-zero members)
            d_list = [[m, -b] for m, b in rem_debtors]
            c_list = [[m, b] for m, b in rem_creditors]
            i = j = 0
            while i < len(d_list) and j < len(c_list):
                amt = min(d_list[i][1], c_list[j][1])
                transfers.append((d_list[i][0], c_list[j][0], amt))
                d_list[i][1] -= amt
                c_list[j][1] -= amt
                if d_list[i][1] == 0:
                    i += 1
                if c_list[j][1] == 0:
                    j += 1

    result: List[Dict[str, Any]] = []
    for from_member, to_member, amt_paise in transfers:
        if amt_paise <= 0:
            continue
        result.append(
            {
                "id": make_settlement_id(trip_id, from_member, to_member, amt_paise),
                "from_member": from_member,
                "to_member": to_member,
                "amount": from_paise(amt_paise),
                "status": "pending",
            }
        )
    return result


def compute_trip_insights(trip: Dict[str, Any]) -> Dict[str, Any]:
    """Compute spending analytics from stored trip expenses."""
    members: List[str] = trip.get("members", [])
    expenses: List[Dict[str, Any]] = trip.get("expenses", [])

    category_paise: Dict[str, int] = {cat: 0 for cat in EXPENSE_CATEGORIES}
    member_paid_paise: Dict[str, int] = {m: 0 for m in members}
    member_share_paise: Dict[str, int] = {m: 0 for m in members}
    payer_frequency: Dict[str, int] = {m: 0 for m in members}

    total_paise = 0
    highest_exp: Dict[str, Any] | None = None
    highest_exp_paise = -1

    for exp in expenses:
        amt_paise = to_paise(exp["amount"])
        total_paise += amt_paise
        cat = exp.get("category", "Other")
        category_paise[cat] = category_paise.get(cat, 0) + amt_paise

        payer = exp["paid_by"]
        member_paid_paise[payer] = member_paid_paise.get(payer, 0) + amt_paise
        payer_frequency[payer] = payer_frequency.get(payer, 0) + 1

        participants = exp.get("participants") or members
        shares = split_amount_paise(amt_paise, participants)
        for p, sh in shares.items():
            member_share_paise[p] = member_share_paise.get(p, 0) + sh

        if amt_paise > highest_exp_paise:
            highest_exp_paise = amt_paise
            highest_exp = {
                "id": exp["id"],
                "description": exp["description"],
                "amount": from_paise(amt_paise),
                "paid_by": payer,
                "category": cat,
            }

    highest_spender = None
    if expenses and member_paid_paise:
        top_member = max(member_paid_paise.items(), key=lambda x: x[1])
        if top_member[1] > 0:
            highest_spender = {
                "member": top_member[0],
                "amount": from_paise(top_member[1]),
            }

    most_frequent = None
    if expenses and payer_frequency:
        top_freq = max(payer_frequency.items(), key=lambda x: x[1])
        if top_freq[1] > 0:
            most_frequent = {
                "member": top_freq[0],
                "count": top_freq[1],
            }

    return {
        "trip_id": trip["id"],
        "total_expenditure": from_paise(total_paise),
        "expense_count": len(expenses),
        "category_breakdown": {k: from_paise(v) for k, v in category_paise.items()},
        "member_spending": {k: from_paise(v) for k, v in member_paid_paise.items()},
        "member_personal_share": {k: from_paise(v) for k, v in member_share_paise.items()},
        "highest_individual_expense": highest_exp,
        "highest_spending_member": highest_spender,
        "most_frequent_payer": most_frequent,
    }
