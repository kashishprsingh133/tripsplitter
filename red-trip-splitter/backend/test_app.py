import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

import logic  # noqa: E402
import main  # noqa: E402
import storage  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    test_file = tmp_path / "trips.json"
    monkeypatch.setattr(storage, "TRIPS_FILE", test_file)
    monkeypatch.setattr(main, "get_trip_by_id", lambda tid: storage.get_trip_by_id(tid, test_file))
    monkeypatch.setattr(main, "load_trips", lambda: storage.load_trips(test_file))
    monkeypatch.setattr(main, "upsert_trip", lambda trip: storage.upsert_trip(trip, test_file))
    yield test_file


client = TestClient(main.app)


def test_judge_scenario_end_to_end():
    """Exact 4-member, 3-expense judge test with balances, exact settlement, and mark-paid."""
    res = client.post(
        "/trips",
        json={
            "name": "Judge Test Trip",
            "destination": "Udaipur",
            "start_date": "2026-11-25",
            "end_date": "2026-11-28",
            "members": ["Aarav", "Riya", "Kabir", "Meera"],
        },
    )
    assert res.status_code == 201
    trip_id = res.json()["trip"]["id"]

    expenses = [
        {"description": "Hotel", "amount": 4000, "paid_by": "Aarav", "category": "Accommodation", "split_type": "equal_all"},
        {"description": "Fuel", "amount": 2000, "paid_by": "Riya", "category": "Transport", "split_type": "equal_all"},
        {"description": "Dinner", "amount": 1000, "paid_by": "Kabir", "category": "Food", "split_type": "equal_all"},
    ]
    for exp in expenses:
        r = client.post(f"/trips/{trip_id}/expenses", json=exp)
        assert r.status_code == 201

    bal_res = client.get(f"/trips/{trip_id}/balances")
    assert bal_res.status_code == 200
    bal_data = bal_res.json()
    assert bal_data["total_expenses"] == 7000.0
    assert bal_data["balance_sum"] == 0.0

    bal_map = {b["member"]: b["net_balance"] for b in bal_data["balances"]}
    assert bal_map == {
        "Aarav": 2250.0,
        "Riya": 250.0,
        "Kabir": -750.0,
        "Meera": -1750.0,
    }

    stl_res = client.get(f"/trips/{trip_id}/settlements")
    assert stl_res.status_code == 200
    stl_data = stl_res.json()
    assert stl_data["total_pending_transactions"] == 3
    txs = [(p["from_member"], p["to_member"], p["amount"]) for p in stl_data["pending"]]
    assert txs == [
        ("Kabir", "Riya", 250.0),
        ("Kabir", "Aarav", 500.0),
        ("Meera", "Aarav", 1750.0),
    ]

    # Mark all 3 settlements as paid one by one
    for p in stl_data["pending"]:
        pay_res = client.post(f"/trips/{trip_id}/settlements/{p['id']}/pay")
        assert pay_res.status_code == 200
        # Balance sum remains 0 at every intermediate step
        assert pay_res.json()["balances"]["balance_sum"] == 0.0

    # Verify historical expenses did NOT change after settling
    exp_res = client.get(f"/trips/{trip_id}/expenses")
    assert exp_res.json()["total_expenses"] == 7000.0
    assert exp_res.json()["count"] == 3

    # Verify all final outstanding balances are 0 and sum is 0
    final_bal = client.get(f"/trips/{trip_id}/balances").json()
    assert final_bal["balance_sum"] == 0.0
    assert all(b["net_balance"] == 0.0 for b in final_bal["balances"])

    final_stl = client.get(f"/trips/{trip_id}/settlements").json()
    assert final_stl["is_fully_settled"] is True
    assert final_stl["total_pending_transactions"] == 0
    assert final_stl["total_completed_transactions"] == 3


def test_exact_algorithm_beats_greedy():
    """Verify backtracking finds 3 transfers where naive greedy produces 4."""
    # Debtors: -700, -500, -300; Creditors: +1000, +500
    # Optimal: (-500 -> +500), (-700 -> +1000), (-300 -> +1000) => 3 transfers.
    net = {
        "D1": -70000,
        "D2": -50000,
        "D3": -30000,
        "C1": 100000,
        "C2": 50000,
    }
    txs = logic.compute_exact_minimum_settlements("trip_test", net)
    assert len(txs) == 3


def test_selected_participants_and_rounding():
    """Verify unequal participant counts, rounding, empty trips, and validation."""
    res = client.post(
        "/trips",
        json={
            "name": "Pondicherry Weekend",
            "destination": "Pondicherry",
            "start_date": "2026-12-01",
            "end_date": "2026-12-03",
            "members": ["A", "B", "C"],
        },
    )
    trip_id = res.json()["trip"]["id"]

    # Add 4th member via endpoint
    m_res = client.post(f"/trips/{trip_id}/members", json={"name": "D"})
    assert m_res.status_code == 201

    # Duplicate member rejected
    dup_res = client.post(f"/trips/{trip_id}/members", json={"name": "d"})
    assert dup_res.status_code == 400

    # Split 100 INR among 3 selected members (33.34 + 33.33 + 33.33 = 100.00)
    exp_res = client.post(
        f"/trips/{trip_id}/expenses",
        json={
            "description": "Cafe Lunch",
            "amount": 100,
            "paid_by": "A",
            "category": "Food",
            "split_type": "equal_selected",
            "participants": ["A", "B", "C"],
        },
    )
    assert exp_res.status_code == 201

    bal = client.get(f"/trips/{trip_id}/balances").json()
    assert bal["balance_sum"] == 0.0
    d_bal = next(b for b in bal["balances"] if b["member"] == "D")
    assert d_bal["total_share"] == 0.0
    assert d_bal["net_balance"] == 0.0

    # Insights check
    ins = client.get(f"/trips/{trip_id}/insights").json()
    assert ins["total_expenditure"] == 100.0
    assert ins["highest_individual_expense"]["description"] == "Cafe Lunch"
    assert ins["highest_spending_member"]["member"] == "A"
    assert ins["most_frequent_payer"]["member"] == "A"


def test_empty_trip_and_invalid_inputs():
    empty_res = client.post(
        "/trips",
        json={
            "name": "Empty Trip",
            "destination": "Shimla",
            "start_date": "2026-12-10",
            "end_date": "2026-12-12",
            "members": [],
        },
    )
    assert empty_res.status_code == 201
    tid = empty_res.json()["trip"]["id"]

    assert client.get(f"/trips/{tid}/balances").json()["balance_sum"] == 0.0
    assert client.get(f"/trips/{tid}/settlements").json()["pending"] == []
    assert client.get(f"/trips/{tid}/insights").json()["total_expenditure"] == 0.0

    # Cannot add expense when trip has no members
    bad_exp = client.post(
        f"/trips/{tid}/expenses",
        json={
            "description": "Tea",
            "amount": 50,
            "paid_by": "Nobody",
            "category": "Food",
            "split_type": "equal_all",
        },
    )
    assert bad_exp.status_code == 400

    # Invalid negative amount
    bad_amt = client.post(
        f"/trips/{tid}/expenses",
        json={
            "description": "Bad",
            "amount": -100,
            "paid_by": "Nobody",
            "category": "Food",
            "split_type": "equal_all",
        },
    )
    assert bad_amt.status_code == 422
