# PROMPT_LOG.md – RED – Trip Splitter

## Build Architecture & Engineering Decisions

1. **Exact Monetary Arithmetic (Integer Paise)**
   - All expense amounts and splits are converted to integer paise (`round(amount * 100)`) inside `backend/logic.py`.
   - Remainder paise from uneven participant counts (e.g., ₹100 / 3) are distributed deterministically so that the sum of personal shares always equals the exact expense amount and the sum of all member net balances is strictly `₹0.00`.

2. **Exact Minimum-Payment Settlement Algorithm**
   - Implemented in `compute_exact_minimum_settlements` (`backend/logic.py`) using:
     1. Exact 1-to-1 opposite-balance pair matching.
     2. Exact backtracking search with `@lru_cache` memoization over remaining non-zero balances, ensuring debtors only pay and creditors only receive.
   - Guarantees the provable global minimum number of transfers (verified by unit test where greedy produces 4 transfers while exact backtracking finds 3).

3. **Non-Destructive Settlement Tracking**
   - Marking a settlement as paid via `POST /trips/{trip_id}/settlements/{settlement_id}/pay` appends a record to `trip.settlement_payments` without creating fake expenses or mutating historical expense totals/insights.
   - Outstanding net balance is computed as `total_paid - total_share + settled_paid - settled_received`, keeping the balance sum at `₹0.00` before, during, and after settlement.

4. **Frontend & UX**
   - Built with semantic HTML, custom CSS (dark navy `#0f172a` sidebar, light `#f4f6fa` workspace, crimson `#dc2626` primary accent, emerald `#16a34a` receivables), Vanilla JS hash routing (`#/dashboard`, `#/create`, `#/trip/:id/:tab`), and Chart.js v4 for Category Doughnut and Member Spending Bar charts.
   - In-flight request locks prevent duplicate trips, duplicate expenses, and double-settlement clicks.
