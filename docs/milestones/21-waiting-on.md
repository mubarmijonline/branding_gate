# 21 Who an approval is waiting on

**Goal:** every approval row says who it is stopped at now (person and role),
so the CEO, who sees every queue, knows whether it is his to sign or whom to
chase.

**Acceptance check:**
- On Expense Approval, the عهدة REQ-94305 (Sarah Gaber) reads "Waiting on Gamal
  Gaber (Account Director, direct manager)".
- A row the viewer must sign reads "Waiting on you".
- Rows on every Approvals page and in the notification pop-up show the line.
- `tests/run.sh` passes, including the new tests in `test_custody.py`.

**Status:** Live 2026-11-29.
