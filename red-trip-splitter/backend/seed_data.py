"""Generate 5 mathematically consistent fictional group trips in backend/data/trips.json."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from logic import compute_exact_minimum_settlements, compute_member_balances_paise  # noqa: E402
from storage import TRIPS_FILE, save_trips  # noqa: E402


TRIP_TEMPLATES = [
    {
        "id": "trip_goa_2026",
        "name": "Goa Monsoon Escape",
        "destination": "North & South Goa",
        "start_date": "2026-08-14",
        "end_date": "2026-08-18",
        "status": "Active",
        "members": ["Ananya", "Rohan", "Vikram", "Neha", "Siddharth"],
        "expense_count": 26,
        "catalog": [
            ("Accommodation", "Beachfront Villa Deposit", (6500, 11000)),
            ("Accommodation", "Boutique Resort Stay - South Goa", (5400, 9200)),
            ("Food", "Beach Shack Seafood Dinner", (1600, 3400)),
            ("Food", "Panjim Cafe Breakfast", (750, 1500)),
            ("Food", "Sunset Tapas & Mocktails", (1200, 2600)),
            ("Food", "Goan Fish Curry Lunch", (900, 2100)),
            ("Transport", "Self-Drive SUV Rental", (3200, 5000)),
            ("Transport", "Fuel Refill - Highway Pump", (1400, 2400)),
            ("Transport", "Scooter Rentals (2 Days)", (1200, 2000)),
            ("Activities", "Dudhsagar Jeep Safari", (2800, 4600)),
            ("Activities", "Kayaking at Palolem", (1500, 2800)),
            ("Activities", "Spice Plantation Guided Tour", (1600, 2900)),
            ("Shopping", "Mapusa Market Souvenirs", (650, 1800)),
            ("Shopping", "Beachwear & Sunscreen", (800, 1900)),
            ("Other", "Toll & Parking Charges", (250, 700)),
        ],
    },
    {
        "id": "trip_ladakh_2026",
        "name": "Leh-Ladakh Bike Expedition",
        "destination": "Leh, Nubra & Pangong",
        "start_date": "2026-06-10",
        "end_date": "2026-06-17",
        "status": "Active",
        "members": ["Arjun", "Karan", "Devika", "Tanvi", "Manav", "Ishaan"],
        "expense_count": 32,
        "catalog": [
            ("Accommodation", "Leh Heritage Homestay", (4800, 8400)),
            ("Accommodation", "Nubra Valley Swiss Tents", (6000, 9800)),
            ("Accommodation", "Pangong Lake Wooden Cottages", (7200, 11500)),
            ("Food", "Thukpa & Momos Dinner", (1100, 2300)),
            ("Food", "High-Altitude Cafe Coffee & Snacks", (700, 1400)),
            ("Food", "Tibetan Kitchen Group Lunch", (1500, 2900)),
            ("Transport", "Himalayan Bike Rentals", (7500, 12000)),
            ("Transport", "Backup Support Vehicle Fuel", (2600, 4400)),
            ("Transport", "Airport Pickup Tempo Traveller", (2200, 3500)),
            ("Activities", "Inner Line Permit & Monastery Passes", (1800, 3000)),
            ("Activities", "Double-Humped Camel Ride", (1400, 2600)),
            ("Activities", "River Rafting at Sangam", (3600, 6200)),
            ("Shopping", "Warm Riding Gloves & Thermals", (1900, 3800)),
            ("Shopping", "Apricot Jam & Pashmina Gifts", (1500, 3400)),
            ("Other", "Portable Oxygen Cans & First Aid", (900, 1800)),
        ],
    },
    {
        "id": "trip_coorg_2026",
        "name": "Coorg Coffee & Mist Retreat",
        "destination": "Madikeri, Coorg",
        "start_date": "2026-09-04",
        "end_date": "2026-09-07",
        "status": "Active",
        "members": ["Priya", "Nikhil", "Shreya", "Aditya"],
        "expense_count": 22,
        "catalog": [
            ("Accommodation", "Coffee Estate Bungalow Stay", (6400, 9600)),
            ("Food", "Coorgi Pandi Curry & Rice Feast", (1300, 2400)),
            ("Food", "Artisan Filter Coffee & Bakery", (500, 1100)),
            ("Food", "Bonfire Barbecue Night", (1800, 3000)),
            ("Transport", "Bengaluru to Coorg Innova Hire", (4200, 6500)),
            ("Transport", "Fuel & Expressway Toll", (1200, 2100)),
            ("Activities", "Abbey Falls & Raja Seat Entry", (400, 900)),
            ("Activities", "Estate Coffee Tasting Walk", (1200, 2200)),
            ("Activities", "Dubare Elephant Camp Visit", (1600, 2800)),
            ("Shopping", "Fresh Roasted Coorg Coffee Beans", (1400, 2800)),
            ("Shopping", "Homemade Spices & Honey", (900, 1900)),
            ("Other", "Driver Allowance & Tips", (800, 1500)),
        ],
    },
    {
        "id": "trip_jaipur_2026",
        "name": "Jaipur Heritage & Forts Tour",
        "destination": "Jaipur & Amer",
        "start_date": "2026-10-02",
        "end_date": "2026-10-05",
        "status": "Active",
        "members": ["Kavya", "Harsh", "Zoya", "Pranav", "Mira"],
        "expense_count": 28,
        "catalog": [
            ("Accommodation", "Restored Haveli Boutique Hotel", (7000, 11200)),
            ("Food", "Dal Baati Churma Royal Thali", (1700, 3200)),
            ("Food", "Johari Bazaar Lassi & Kachori", (450, 950)),
            ("Food", "Rooftop Dinner Overlooking Nahargarh", (2400, 4300)),
            ("Transport", "Full-Day AC Cab Sightseeing", (2600, 4200)),
            ("Transport", "Auto-Rickshaw Old City Hopping", (400, 900)),
            ("Activities", "Amer Fort & Sheesh Mahal Tickets", (1000, 2100)),
            ("Activities", "Light & Sound Show at Amer", (1250, 2250)),
            ("Activities", "Block Printing Workshop", (2000, 3500)),
            ("Shopping", "Bapu Bazaar Mojari & Textiles", (1800, 3900)),
            ("Shopping", "Blue Pottery Decor Pieces", (1100, 2500)),
            ("Other", "Audio Guides & Locker Fees", (350, 800)),
        ],
    },
    {
        "id": "trip_manali_2026",
        "name": "Manali & Kasol Winter Trail",
        "destination": "Old Manali, Solang & Kasol",
        "start_date": "2026-11-12",
        "end_date": "2026-11-17",
        "status": "Settled",
        "members": ["Rhea", "Samar", "Esha", "Yash", "Varun", "Tanya"],
        "expense_count": 34,
        "catalog": [
            ("Accommodation", "Pinewood Chalet Old Manali", (6800, 10800)),
            ("Accommodation", "Parvati Valley Riverside Cottages", (4800, 8200)),
            ("Food", "Riverside Cafe Woodfired Pizza", (1600, 3100)),
            ("Food", "Himachali Siddu & Trout Platter", (1400, 2700)),
            ("Food", "Hot Chocolate & Bakery Breakfast", (800, 1600)),
            ("Transport", "Volvo Overnight Sleeper Tickets", (5400, 8400)),
            ("Transport", "Local Tempo Traveller Solang-Atal", (3200, 5200)),
            ("Activities", "Solang Paragliding & Snow Tube", (5500, 9600)),
            ("Activities", "Kheerganga Trek Guide & Gears", (3400, 5800)),
            ("Activities", "Hot Springs & Cafe Music Night", (1100, 2200)),
            ("Shopping", "Kullu Woollen Shawls & Caps", (1800, 3600)),
            ("Other", "Trekking Pole & Boot Rentals", (900, 1800)),
        ],
    },
]


def generate_sample_trips() -> list[dict]:
    rng = random.Random(202609)
    trips = []

    for t_idx, tmpl in enumerate(TRIP_TEMPLATES):
        members = tmpl["members"]
        start_dt = datetime.strptime(tmpl["start_date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        end_dt = datetime.strptime(tmpl["end_date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        span_days = max(1, (end_dt - start_dt).days)

        expenses = []
        catalog = tmpl["catalog"]

        for e_idx in range(tmpl["expense_count"]):
            cat, desc, (low, high) = catalog[e_idx % len(catalog)]
            if e_idx >= len(catalog):
                cat, desc, (low, high) = rng.choice(catalog)
                desc = f"{desc} (#{(e_idx // len(catalog)) + 1})"

            # Round amounts cleanly to multiples of 50 or 25 INR for realistic readability
            raw_amt = rng.randint(low // 25, high // 25) * 25
            payer = members[(e_idx + t_idx) % len(members)] if e_idx < len(members) else rng.choice(members)

            # Mix equal_all (approx 60%) and equal_selected (approx 40%)
            if e_idx % 5 in (1, 3):
                split_type = "equal_selected"
                k = rng.randint(2, len(members) - 1)
                participants = sorted(rng.sample(members, k), key=members.index)
                if payer not in participants and rng.random() < 0.7:
                    participants[0] = payer
                    participants = sorted(set(participants), key=members.index)
            else:
                split_type = "equal_all"
                participants = list(members)

            exp_dt = start_dt + timedelta(days=rng.randint(0, span_days), hours=rng.randint(8, 22))
            expenses.append(
                {
                    "id": f"exp_{t_idx + 1}_{e_idx + 1:02d}",
                    "description": desc,
                    "amount": float(raw_amt),
                    "paid_by": payer,
                    "category": cat,
                    "split_type": split_type,
                    "participants": participants,
                    "date": exp_dt.strftime("%Y-%m-%d"),
                    "created_at": exp_dt.isoformat(),
                }
            )

        trip = {
            "id": tmpl["id"],
            "name": tmpl["name"],
            "destination": tmpl["destination"],
            "start_date": tmpl["start_date"],
            "end_date": tmpl["end_date"],
            "status": "Active",
            "members": members,
            "expenses": expenses,
            "settlement_payments": [],
            "created_at": (start_dt - timedelta(days=3)).isoformat(),
        }

        # For the 5th trip ("Settled"), compute exact settlements and mark them paid
        if tmpl["status"] == "Settled":
            stats = compute_member_balances_paise(trip)
            net_map = {m: s["net_balance"] for m, s in stats.items()}
            pending = compute_exact_minimum_settlements(trip["id"], net_map)
            for p_idx, s in enumerate(pending):
                trip["settlement_payments"].append(
                    {
                        "id": f"pay_{t_idx + 1}_{p_idx + 1:02d}",
                        "settlement_id": s["id"],
                        "from_member": s["from_member"],
                        "to_member": s["to_member"],
                        "amount": s["amount"],
                        "paid_at": (end_dt + timedelta(days=1, hours=p_idx)).isoformat(),
                        "status": "paid",
                    }
                )
            trip["status"] = "Settled"

        # Verify mathematical consistency: sum of net balances == 0
        final_stats = compute_member_balances_paise(trip)
        total_net = sum(s["net_balance"] for s in final_stats.values())
        assert total_net == 0, f"Balance sum mismatch in {trip['id']}: {total_net}"
        if tmpl["status"] == "Settled":
            assert all(s["net_balance"] == 0 for s in final_stats.values())

        trips.append(trip)

    return trips


if __name__ == "__main__":
    generated = generate_sample_trips()
    save_trips(generated, TRIPS_FILE)
    print(f"Generated {len(generated)} trips into {TRIPS_FILE}")
    for t in generated:
        total = sum(e["amount"] for e in t["expenses"])
        print(
            f" - {t['name']} ({t['status']}): {len(t['members'])} members, "
            f"{len(t['expenses'])} expenses, INR {total:,.2f}, "
            f"{len(t['settlement_payments'])} recorded settlements"
        )
