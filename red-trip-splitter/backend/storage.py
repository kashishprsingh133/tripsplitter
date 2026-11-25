import json
import os
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA_DIR = Path(__file__).resolve().parent / "data"
TRIPS_FILE = DATA_DIR / "trips.json"

_file_lock = threading.Lock()


def ensure_data_file(file_path: Path = TRIPS_FILE) -> None:
    """Ensure the data directory and JSON storage file exist."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    if not file_path.exists():
        file_path.write_text(json.dumps({"trips": []}, indent=2), encoding="utf-8")


def load_trips(file_path: Path = TRIPS_FILE) -> List[Dict[str, Any]]:
    """Load all trips from JSON storage."""
    with _file_lock:
        ensure_data_file(file_path)
        raw = file_path.read_text(encoding="utf-8").strip()
        if not raw:
            return []
        data = json.loads(raw)
        if isinstance(data, dict) and "trips" in data:
            return data["trips"]
        if isinstance(data, list):
            return data
        return []


def save_trips(trips: List[Dict[str, Any]], file_path: Path = TRIPS_FILE) -> None:
    """Atomically write all trips to JSON storage."""
    with _file_lock:
        ensure_data_file(file_path)
        tmp_path = file_path.with_suffix(".json.tmp")
        payload = {"trips": trips}
        tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp_path, file_path)


def get_trip_by_id(trip_id: str, file_path: Path = TRIPS_FILE) -> Optional[Dict[str, Any]]:
    """Return a single trip dict by ID or None."""
    trips = load_trips(file_path)
    for trip in trips:
        if trip.get("id") == trip_id:
            return trip
    return None


def upsert_trip(updated_trip: Dict[str, Any], file_path: Path = TRIPS_FILE) -> Dict[str, Any]:
    """Insert or update a trip in JSON storage."""
    with _file_lock:
        ensure_data_file(file_path)
        raw = file_path.read_text(encoding="utf-8").strip()
        data = json.loads(raw) if raw else {"trips": []}
        trips = data.get("trips", []) if isinstance(data, dict) else data

        replaced = False
        for idx, t in enumerate(trips):
            if t.get("id") == updated_trip["id"]:
                trips[idx] = updated_trip
                replaced = True
                break
        if not replaced:
            trips.append(updated_trip)

        tmp_path = file_path.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps({"trips": trips}, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp_path, file_path)
        return updated_trip
