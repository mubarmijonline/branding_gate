# 23 Finance Approvals for the whole Finance team

**Goal:** everyone in Finance, and the CEO, sees what waits for Finance, finds
it on the Approvals menu, and is notified when something arrives. Deciding
stays with whoever holds the approval.

**Acceptance check:**
- A Finance member opens Finance Approvals from the Approvals menu: the queues
  show, with a "View only" line and no approve, decline or transfer control.
- The Finance Manager sees the same page with its controls and a number on
  the menu.
- A manager approving an expense sheet notifies the Finance Manager (waiting
  on them) and the Finance members (announcement).
- Someone outside Finance gets no page.
- `tests/run.sh` passes, including `tests/test_finance_team.py`.

**Status:** Live 2026-12-01.
