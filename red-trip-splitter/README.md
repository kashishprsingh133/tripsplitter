# RED – Trip Splitter

> **"Travel together. Settle smarter."**

A modern fintech group travel expense management application built with **FastAPI**, **JSON file persistence**, **HTML/CSS/Vanilla JavaScript**, and **Chart.js**. It calculates exact member net balances and computes the provably minimum number of settlement payments using **exact backtracking with memoization**.

---

## Project Structure

```text
red-trip-splitter/
├── backend/
│   ├── main.py          # FastAPI routes & request validation
│   ├── models.py        # Pydantic schemas
│   ├── logic.py         # Balance calculation, rounding & exact minimum-transfer solver
│   ├── storage.py       # Thread-safe atomic JSON file persistence
│   ├── seed_data.py     # Generates 5 mathematically consistent sample trips
│   ├── test_app.py      # Pytest suite covering Judge Test & edge cases
│   └── data/
│       └── trips.json   # Persisted trips, expenses & settlement records
├── frontend/
│   ├── index.html       # Dashboard, Create Trip, & 5-tab Trip Workspace
│   ├── style.css        # Modern fintech dark-navy + red aesthetic
│   └── script.js        # API client, hash routing, Chart.js analytics
├── README.md
├── PROMPT_LOG.md
└── requirements.txt
```

---

## Quick Launch Instructions

### 1. Install Dependencies (already installed in `.venv` if using the provided environment)
```bash
cd red-trip-splitter
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Start the Backend Server (Port `8000`)
```bash
cd red-trip-splitter/backend
../.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
Backend API docs will be available at: `http://127.0.0.1:8000/docs`

### 3. Start the Frontend Server (Port `3000`)
Open a second terminal:
```bash
cd red-trip-splitter/frontend
python3 -m http.server 3000
```
Open **`http://127.0.0.1:3000`** in your browser.

---

## API Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/trips` | List all trips & dashboard KPIs |
| `POST` | `/trips` | Create a new trip |
| `GET` | `/trips/{trip_id}` | Get full trip details |
| `POST` | `/trips/{trip_id}/members` | Add a member to a trip |
| `GET` | `/trips/{trip_id}/expenses` | Get expense history |
| `POST` | `/trips/{trip_id}/expenses` | Add expense (`equal_all` or `equal_selected`) |
| `GET` | `/trips/{trip_id}/balances` | Get exact member net balances |
| `GET` | `/trips/{trip_id}/settlements` | Get optimal pending & completed settlements |
| `POST` | `/trips/{trip_id}/settlements/{settlement_id}/pay` | Mark a settlement payment as paid |
| `GET` | `/trips/{trip_id}/insights` | Get Chart.js analytics & spending metrics |

---

## Running Automated Tests

```bash
cd red-trip-splitter
.venv/bin/pytest -v backend/test_app.py
```
