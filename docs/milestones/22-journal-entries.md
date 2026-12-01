# 22 Journal entries written by hand

**Goal:** Finance writes a journal entry (قيد يومية) on any accounts of the
Finance Tree, debit and credit, two lines or more, and it reaches the trial
balance and the ledgers at once. The Daily Journal reads in Debit and Credit.

**Acceptance check:**
- Daily Journal has a Journal Entry button for whoever approves finance
  transactions. Choosing the second account fills its amount on the side that
  balances the entry; "Add line" adds a third.
- An entry that does not balance, has one line, or a line with no account or
  both sides is refused and nothing is written.
- A saved entry moves its accounts on the Finance Tree and the trial balance
  still balances. A line on a payment method moves its balance; a line on a
  client or supplier is on their statement.
- Reverse posts the mirror entry and puts every balance back; it works once.
- Daily Journal columns are Debit and Credit.
- `tests/run.sh` passes, including `tests/test_journal_entries.py`.

**Status:** Live 2026-12-01.
