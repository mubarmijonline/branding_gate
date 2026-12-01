# 24 Regular stock through Finance, on 1105

**Goal:** regular inventory is on the Finance Tree as مخزون (1105). Every
movement on it is approved by Finance first, booked debit and credit, and
stock bought is owed to its supplier and paid as any supplier is.

**Acceptance check:**
- Stock In on a regular item without a supplier is refused. With one, it says
  "Sent to Finance", the stock does not move, and it shows as waiting on the
  item page and the inventory page.
- Finance Approvals shows it under "Stock movements"; a Finance member sees
  it without buttons; the Finance Manager approves it.
- After approval the stock rises, 1105 is debited the cost, the supplier's
  statement shows "Stock received" for the same amount, and the tree balances.
- Stock out approved: debit 5101, credit 1105 at average cost. One that no
  longer fits the shelf cannot be approved.
- Declined (with a reason) or withdrawn: nothing moves.
- Credit inventory moves at once, as before.
- `tests/run.sh` passes, including `tests/test_inventory_finance.py`.

**Status:** Live 2026-12-01.
