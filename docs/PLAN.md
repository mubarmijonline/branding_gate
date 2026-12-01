# Plan — عهدة, on its way up and back down

Everything here is **عهدة**: money the company hands to a person, which that
person spends against real work and eventually accounts for. One idea runs
through it — **money moves one layer at a time, and the layer above you signs
before Finance ever sees it.**

Status: **signed off. Building.**

## The shape of it

**One running عهدة per person.** Not a numbered advance each time: a single
custody balance that approved requests add to and approved expenses draw down.
That is the balance already in `user_finance_balances`, so nothing recorded so
far is lost or re-entered.

```
        request  ──► manager ──► Finance ──►  ┌──────────────┐
                                              │   عهدة       │
        expense  ◄── manager ◄── Finance ◄──  │  (a running  │
        (against a sales request)             │   balance)   │
                                              └──────┬───────┘
                                    return leftover  │
                                    recorded by Finance
                                    back onto a payment method
```

### Decided

1. **A sales request per expense line**, not per sheet.
2. **The manager may edit any money value** — the expense amounts and the
   requested عهدة amount alike. The original is kept either way.
3. **No re-confirmation by the submitter.** A manager's edit goes straight on to
   Finance, as asked.
4. **The CEO's own request** goes straight to Finance.
5. **Leftover عهدة is returned and recorded.**
6. **تسوية عهدة is raised by the person holding it**, not by Finance. Whenever
   someone has a remaining balance they get a *Settle عهدة* action showing what
   they were given, what they have spent against sales requests, and what is
   left. They declare the amount they are handing back; Finance confirms it has
   arrived, chooses the payment method it goes onto, and only then does the
   عهدة fall. A settlement is one more row on `user_balance_transfers` with
   `transfer_type = 'settlement'`, so it queues, notifies and reads exactly like
   a request, in the other direction. No manager step: handing money back is not
   spending it. *(Say so if you want the manager on this one too.)*

---

## 1. Balance request

### The flow you asked for

```
someone asks for balance
      │
      ├─ the line above approves         ← any of them, never the CEO
      │
      ├─ Finance approves (picks the payment method)
      │
      └─ the money lands on their balance
```

### Who skips the manager step

Nine people report directly to the CEO and are therefore their own top layer:

Sales Head · Assistant · Marketing Manager · Finance Manager · Account Director ·
2D Designer Head · 3D Head · Operations Manager · Pricing Manager

Their requests are created already waiting on Finance. Everyone else — team
leaders and members — waits on their own manager first. The rule is read from
`user.manager_id`, not from a list of names, so it survives a transfer or a new
hire with no edit here.

### What changes

**`user_balance_transfers`**

| Column | Why |
|---|---|
| `status` gains `pending_manager`, `pending_finance` | Two queues need two words. `pending` cannot say who is holding it |
| `manager_approved_by`, `manager_approved_at`, `manager_notes` | Same three columns, same names, as `expense_tracking` already uses |

Existing rows: both are `approved`, so the migration maps nothing and nothing
moves. There are no live pending requests to strand.

**Permissions**

- `user_balance.approve_manager` — new. Granted at `team` scope to every role
  that has people under it (heads and team leaders).
- `user_balance.approve` — unchanged, and now means *the Finance step*.

**Who may approve whom.** Holding the permission is not enough: the route checks
that you are somewhere in the line *above* the requester — their manager, their
manager's manager, and so on up to but never including the CEO. Any one of them
can act and all of them are told, so a leader on leave cannot hold up their
member's عهدة while the head is right there. Same rule as targets — reading
follows scope, writing is narrower and is checked in the route.

**Routes**

- `POST /api/finance/balance-requests/<id>/manager-approve` — new
- `POST /api/finance/balance-requests/<id>/manager-reject` — new, reason required
- the existing approve/reject become the Finance step and refuse anything not
  already `pending_finance`

**Queues.** The approvals page gains a "Waiting on me" list for managers. The
existing Balance Requests tab keeps showing Finance its own queue.

---

## 2. Recording an expense

### The flow you asked for

```
someone records an expense, against a sales request that exists
      │
      ├─ their manager approves        ← and may correct any of the amounts first
      │
      ├─ Finance approves
      │
      └─ posted as it is today: one income line in, one expense line out
         per item, against that item's category
```

### What changes

**Every expense line names a sales request.** `expense_tracking_items` gains
`sales_request_id`, required, validated against `sales_request` on the way in —
not free text, not a number nobody checks. Per line rather than per sheet, so one
submission can cover work on two requests. *(Confirm: per line, or one for the
whole sheet?)*

`/my-expenses` already requires a sales request; this brings the reimbursement
sheet in line with it.

**The manager approves, and may edit first.** Today `manager-approve` accepts
anyone holding the permission, for anybody's sheet — it never looks at the
reporting line. It will check it, exactly like the balance step.

Editing amounts is `expense_tracking.edit_amount`, today Finance-only. The
manager gets it at `team` scope while the sheet is still `pending`. The original
figure is already kept in `original_total_amount` / `original_amount`, so what
was claimed and what was approved both stay on the record and the submitter can
see the difference.

**Finance is unchanged.** Once the manager sends it on, everything Finance does
today happens exactly as it does now — the income transaction, the per-item
expense transactions, the category posting, the balance deduction.

**Notifications** at every hop, to the person who has to act next and to the
submitter when the answer comes back. Nothing in either flow is silent.

---

## What I am not deciding for you

1. **SR per line or per sheet?** Plan assumes per line.
2. **May a manager change the *balance* amount** the way they can change an
   expense amount? Plan assumes no — a balance request is approved or refused as
   asked.
3. **After a manager edits an amount, does the submitter re-confirm?** Plan
   assumes no: it goes straight to Finance, as you described.
4. **The CEO's own balance request** — plan assumes it goes straight to Finance.

---

## Order of work

1. Migration: the new columns and statuses. DDL outside any transaction, since
   `ALTER TABLE` commits implicitly in MySQL.
2. `rbac.py`: the new permission and its grants; re-seed.
3. Balance: manager step, the two routes, the skip rule, the queues.
4. Expense: the SR link and its validation, the reporting-line check, the
   manager's edit window.
5. Tests: the skip rule, the reporting-line refusals, an SR that does not exist,
   the money posted at the end.
6. Deploy, then verify each flow in the browser as a member, a manager and
   Finance.

---

# Client Accounts (Finance), 2026-10-16

**Ask:** one Finance page with every client and parent company, each with a
profile showing its requests, items and transactions in depth; every
transaction from an SR tied to that SR's client; a full report.

**Found:** FIN202610-59779, an approved EGP 20,000 Client Payment, was saved
with no client and no SR. Nothing required either on a Client Payment.

**Rule (server-side, `link_transaction_to_request`):**
- A transaction naming an SR takes its client from the SR; naming a different
  client alongside is refused.
- A Client Payment (category 1) must name its SR.
- Old unlinked Client Payments are listed and can be linked once
  (`POST /api/finance/transactions/<id>/link-request`, logged as `modified`).

**Figures (one loader, `client_accounts_data`, feeds page, profiles, workbook):**
quoted = all item sell; approved = items the client approved; collected =
approved income; pending = income awaiting approval; outstanding = approved
minus collected; margin = approved sell minus approved cost; paid out =
approved expenses on the party's requests. Requests dated by created_at,
transactions by transaction_date.

**Screens:** `/finance/accounts` (companies, expandable to clients),
`/finance/accounts/company/<id>`, `/finance/accounts/client/<id>`
(profile, figures, requests expandable to items, transactions, clients).
Full Report: `/api/finance/accounts/report` (Companies, Clients, Requests,
Items, Transactions, Unlinked Payments), for all or one party, in a date range.
Access: `finance_report.view`; linking: `finance_txn.approve`.

---

# Arabic interface, 2026-10-16

**Ask:** Arabic across the whole system, an easy EN/AR toggle, English by default.

**Approach:** a dictionary applied in the page, not gettext. 45 templates and
~64k lines of markup, plus text that JavaScript builds at runtime (tables,
popups, notifications), would take weeks to mark up by hand and would still
miss the runtime text. Instead:
- The choice lives in a `bg_lang` cookie (`/lang/ar`, `/lang/en`, one year),
  default `en`. `<html lang dir>` follow it on every page, login included.
- Arabic only: `static/css/bg-rtl.css` (RTL flips for Bootstrap 4 utilities,
  dropdowns, modals, inputs, tables, select2, icons; Cairo font),
  `static/i18n/ar.js` (English -> Arabic, ~3.6k entries, `{0}` holes for
  numbers and names) and `static/js/bg-i18n.js` (translates text, placeholders,
  tooltips, button labels and native dialogs as they reach the page, through a
  MutationObserver). English loads none of it.
- Data stays as entered: names, items, codes and amounts are not translated.
  Whatever fills a `{0}` hole is shown as stored; the server sends the
  dictionary words that are also stored values (`i18n_protected_words`, the
  overlap only, cached 10 min), and those are never translated; text already
  written "English | عربي" is left as written. `data-no-i18n` opts an element out.
- Not translated: Excel/PDF exports and stored notification text that has no
  pattern in the dictionary.

**Maintenance:** `python3 scripts_i18n_missing.py` lists strings the pages use
that the dictionary lacks; translate them and add them to `static/i18n/ar.js`.

---

# Receipts on My Expenses, 2026-10-18

**Ask:** optional photos or documents when adding an expense, shown clearly on
the Sales Request it was spent on.

- `expense_attachments` (`expense_attachments_migration.sql`), files under
  `private_uploads/expenses/<expense_id>/`, outside the nginx-served `uploads/`.
- Upload/remove by the expense's owner until Finance decides (draft, submitted,
  manager_approved); photos, PDF, Word, Excel; 10MB each, 10 per expense.
- Read through `/api/expense-attachments/<id>`: the owner, an approver whose
  `expense_tracking.view` scope reaches the owner, or anyone who may open the
  linked request.
- Shown in My Expenses (Files column), the approval screens (paperclip), and an
  "Expenses & Receipts" section on the Sales Request page (sent expenses only,
  approved and awaiting totals). Shared viewer: `static/js/bg-expense-files.js`.

---

# Uploaded files behind the login, 2026-10-18

nginx served `uploads/` from disk to anyone holding a link (item attachments,
costing alternatives and proposals, company documents, request files). The
public `location /uploads/` is gone from `branding_gate_nginx.conf`; requests
reach `serve_upload` (`/uploads/<path>`), which wants a session and:
- `items/`, `alternatives/`, `costing/`, `sales_requests/`: an item desk
  permission (costing, pricing, approved items, client approval, negotiation,
  supplier report), or `sales_request.view` whose scope reaches the request owner;
- `companies/`: `company.view` or `client.view`;
- anything else: refused. Paths outside `uploads/` are 404.
Responses are `Cache-Control: private`. Stored URLs are unchanged.

---

# Client invoices and statements of account, 2026-10-19

**Ask (George, Finance head):** the client side of the books. Invoices built
from the company's item list, issued by the client's account people, posted
to the client's account, and a statement of account per client.

**Decided with Ahmed:**
- The account manager drafts the invoice and sends it to Finance; George
  posts it. Only a posted invoice counts on the client's account.
- Lines come from the Sales Request's client-approved items (with their
  prices), each given an item code from George's list; lines can be edited,
  removed or added.
- VAT 14% is always added; the 1% commercial-profits tax (أ.ت.ص) is deducted
  per invoice, ticked by default.
- The item list (104 codes, Arabic and English names) comes from George's
  Excel; Finance imports it on the Invoice Items page and maintains it there.

**Arithmetic (matches the sample, invoice 2452):** per line, sales value =
qty × price − cash discount; VAT = 14% of sales value. Invoice: subtotal =
Σ sales value; VAT = Σ line VAT; profit tax = 1% of subtotal when ticked;
total = subtotal + VAT − profit tax (157,600 + 22,064 − 1,576 = 178,088).
Money in Decimal, rounded to 2 places per line. Pure logic in `invoicing.py`.

**Data:** `invoice_catalog` (code, name_ar, name_en, active); `client_invoice`
(number assigned on posting, unique; SR, company, client, invoice date,
billing month, rates, totals, status draft → submitted → posted, or returned
with a reason); `client_invoice_line`. Company code = company id; registration
number = the company's tax number.

**Permissions:** `invoice.view` (scoped like sales requests on the
sales/account ladder; all for Finance), `invoice.create` (own; sales/account),
`invoice.post` (Finance manager), `invoice_catalog.edit` (Finance manager).

**Screens:** Finance > Invoices (list by stage, new invoice from an SR,
review and post or return), printable invoice in the sample's layout, Invoice
Items (catalog with Excel import), and a Statement tab on each client /
company profile in Client Accounts (posted invoices debit, approved payments
credit, running balance, date range with opening balance, Excel export).
Client Accounts gains Invoiced and Balance due.

**Revised 2026-10-19 (George's statement sample, Ahmed's notes):** lines are
only the SR's client-approved items (server-enforced, name from the SR, no
typed lines); an invoice takes its serial when drafted, from
`invoice_series.next_number` (set once by Finance to continue the paper
series) or the highest used + 1; a cancelled draft releases its number. The
statement follows George's sheet (Date, Job code, Invoice no., Description,
Debit, Credit, Balance; cash collections to the safe, cheque / bank to the
bank by payment-method type) and opens with balances brought forward
(`client_opening_balance`, set by Finance). Combined balances by company or
client: `/api/finance/accounts/balances`. Pages are full width. In Arabic the
minus sign follows the amount (bg-i18n `minusAfter`).

**Refunds and money on posting, 2026-10-19:** a refund is a `client_invoice` of
kind `refund` against a posted invoice (`refund_of`), lines chosen from it with
each ticked line refunded in full (what is left of it; revised 2026-10-19, no
partial quantities) (`refund_of_line`), at its prices and taxes; own
series R-n (`invoice_series` id 2). Posting either kind requires a payment
method and an amount (default the total, 0 = owed): `book_client_money` books
an approved Client Payment (income) or Client Refunds (expense) transaction,
moving the payment method balance with history, so it reaches Finance's
balances and reports. Statement: refund = credit, refund paid back = debit;
Client Accounts' Invoiced is net of refunds. Finance > Clients groups Client
Accounts & Statements, Invoices & Refunds and Combined Balances.

# Supplier accounts and one Finance bar, 2026-10-19

**Ask:** the same as Clients, for suppliers: what we owe each one, what we paid,
a statement and combined balances; and the Finance page links on every Finance
page.

**Ledger (`supplier_ledger_entries`):** credit (we owe) = balance brought
forward (`supplier_opening_balance`, set by Finance; negative = advance) + the
cost (`total_cost`) of SR items with that supplier once the client approved
them; debit (we paid) = approved expense transactions carrying `supplier_id`
(Finance's own and staff expenses Finance approved). Balance = credit − debit.
Credit stock held from the supplier is listed on the statement as goods only.

**Screens:** Finance > Suppliers > Supplier Accounts & Statements
(`/finance/suppliers`, all suppliers with opening, purchases, paid, owed,
period filter, Excel مجمع حسابات الموردين) and one statement per supplier
(`/finance/suppliers/<id>`, Excel كشف حساب مورد). Record payment (perm
`finance_txn.approve`) books an approved Supplier Payments expense from a
payment method via `book_client_money(..., supplier_id=)`, so it shows in
Finance Management. API under `/api/finance/supplier-accounts`.

**Finance bar:** `_finance_nav.html`, included by `main.html` on every Finance
endpoint (Overview, Management, Approvals; Clients; Suppliers; Expenses), each
link behind its own permission. Replaces `_clients_nav.html`.

# Chart of accounts replaces the Finance Tree, 2026-10-22

**Ask:** replace the income/expense category tree with Branding Gate's chart of
accounts (دليل الحسابات), with its codes. Decided with Ahmed: the chart sits over
the existing cash entries (no double entry); the system's own bookings map to:
client payment → 1103 العملاء, supplier payment → 2101 الموردين, custody,
staff loan and loan repayment → 1110 سلف وعهد للموظفين, opening balance → 3101
راس المال, client refund → 4102 مردودات ومسموحات المبيعات, other income → 4201.

**Chart:** `finance_chart.py` holds the sheet (classes 1-6, groups, accounts),
with two fixes: قروض بنكية is 2201 (the sheet repeated 2101), and spelling
(البيعية، الأثاث، المستحقة). `finance_categories` gains `account_code`
(unique) and `category_type` gains asset / liability / equity (class 1 asset,
2 liability, 3 equity, 4 income, 5-6 expense). The system rows keep their ids
(1, 2, 3, 4, 10, 11, 16, 44, 46) and become their accounts, so every booking in
the code is unchanged; custody and loans become four sub-accounts of 1110
(111001 صرف عهدة = 16, 111002 تسوية عهدة = 44, 111003 سلف = 11, 111004 سداد سلف
= 3). The old non-system categories are removed (no transactions use them
after the 2026-10-22 reset).

**Posting:** a transaction posts to one leaf account: `category_id` = the
account, `subcategory_id` NULL. Pickers keep their two-level shape (group, then
account); `posting_account()` turns any (category, sub-category) pair into the
leaf and refuses a group that has accounts under it. Applied wherever a
category comes from a request (add transaction, staff expense approval single
and bulk, expense-tracking approval). The single staff-expense approval no
longer defaults to the deleted Operational Expenses; a category is required.

**Values in the tree (revised 2026-10-22, Ahmed):** only approved finance transactions, each under the account it was posted to: money in and money out per account, rolled up to group and class. No figures derived from SRs, invoices or live balances (those were showing supplier SR costs on 2101 before anything was paid). The income statement still counts posted invoices on 4101 and refunds on 4102. Every payment method is a row under 1101 (cash) or 1102 (bank), built from payment_methods each time, with the approved money through it and its current balance; + on 1101 / 1102 adds a payment method of that kind.

**Reports:** the income statement and analytics roll up by group over classes
4 (revenue) and 5-6 (costs and expenses). 4101 Sales also counts posted
invoices (subtotal) and 4102 posted refunds (minus), since client payments now
go to 1103, not to revenue. The balance sheet is unchanged.

**Editing:** add an account or sub-account under any node (code suggested as
the next free one under the parent, editable, unique, must start with the
parent's code), rename, re-code and delete non-system ones. Classes and the
mapped system accounts cannot be renamed or deleted. The Categories tab shows
the same chart.

**Transfers between payment methods (2026-10-22):** in Add Income / Add Expense
the Account list also offers the other payment methods (Finance approvers only).
Saving books an approved transfer (`/api/finance/payment-methods/transfer`): out
of the source method posted to the target's account (1101 / 1102), into the
target posted to the source's. The tree shows it on both methods' rows; the
income and expense totals leave postings to 1101 / 1102 out.

**Opening balances are capital (2026-10-22):** a payment method's opening amount
and any later balance adjustment are booked as an approved transaction on 3101
راس المال (`book_capital`: in when the balance rises, out when it falls), not a
bare balance change. The balance sheet's equity shows Capital (class 3 net) and
its earnings, like the income/expense cards, leave capital and transfers out, so
cash on one side equals capital on the other. Ahmed's 100,000 opening on
Branding Gate CIB (history row 264, no transaction) was re-booked this way.

**Double entry in the tree (2026-10-22):** the tree reads a journal derived on
the fly from approved records (`chart_journal`), so Σ debit = Σ credit always:
a transaction debits / credits its payment method's account (1101 / 1102, each
method a row) against the account chosen; a transfer leg is only its own side;
a refund paid back debits 1103. A posted invoice: Dr 1103 total, Dr 1107 the
1% withheld (`WITHHOLDING_TAX_ACCOUNT`; Ahmed named 2104, to confirm), Cr 4101
before tax, Cr 2103 VAT; a posted refund the reverse on 4102. Columns Debit /
Credit / Balance (normal side); the tree opens collapsed to the six classes,
with search opening the branches it matches, and expand / collapse all. Still
outside the journal: supplier costs on SRs (no Finance approval step yet).

**Posting is not payment (2026-10-22, Ahmed):** posting an invoice asks only its
number and shows the entry it books (Dr 1103 + 1107 / Cr 4101 + 2103); no payment
method. The client's money is collected later with Record payment received
(Client Payment: Dr cash / Cr 1103); a posted refund is paid back with Pay back
to client (Client Refund: Dr 1103 / Cr cash). The post API still books money if
a payment method is sent.

**Daily Journal and ledgers (2026-10-22, Ahmed):** the 1% withheld is booked on
2104 (`WITHHOLDING_TAX_ACCOUNT`), not 1107. The Approved Transactions tab is the
Daily Journal (دفتر اليومية): approved transactions plus posted invoices and
refunds (shown "On account", amount muted, opening the invoice). Any row of the
Finance Tree opens its ledger (`/api/finance/tree/ledger`: every journal line
under that code or payment method, running balance, Excel).

# Mobile shell, 2026-10-26

**Ask (the client):** the system is very poor on phones. Decided with Ahmed:
an app shell (bottom tab bar + a More sheet holding every menu), every table
as one card per row through one shared mechanism, installable PWA with phone
push, everything in one release.

**Done:** see docs/milestones/07-mobile-shell.md. One phone-only stylesheet
(`bg-mobile.css`) and one script (`bg-mobile.js`) on every page; desktop
untouched. Tabs and the More sheet come from the navbar's own gated markup
(keyed on menu ids, so Arabic keeps them). Cards: cells labelled from headers,
title and actions columns picked by heuristic, overridable per table. Push:
`bg-push.js` + `/api/push/register` + `push_to_users` on every bell
notification through the app's Firebase project; `BG_FCM_VAPID_KEY` in `.env`
(read by the systemd unit) turns it on.

## Operations board: unassigned pool, 2026-10-27

David (Operations Manager): his leader and members tapped the "New Sales
Request #18921" notification and saw nothing pending. The board hid every item
not assigned to the viewer, and a fresh request has no assignments yet, so only
the Head could see what the whole department had just been told about.

Rule now (`get_operations_requests`): a restricted viewer (team / own) sees an
item while it is on nobody's desk, on their own desk, or handed out by them;
an item on somebody else's desk stays hidden. Withdrawing the last assignment
puts the item back in the pool. Tests: `OperationsListScopeTest`.

## Extra permissions and notification classes, 2026-10-27

Two requests from Ahmed.

1. **Extra permissions without a code change.** Ahmed tried to give Gamal
   `sales_request.delete` from the person modal and could not: role grants are
   generated from `rbac.SEED_MATRIX` by `seed_rbac.py`, which rebuilds
   `role_permission` on every run, so the screen was read-only on purpose.
   Plan: a second, additive layer that seeding never touches.
   - Table `permission_grant` (target_type role | department | team | user,
     target_id, permission_code, scope, granted_by, granted_at), unique per
     target and permission. A "team" is a leader and everyone reporting to
     them (`user.manager_id`), the same tree the org chart draws.
   - `load_permissions` merges the person's matching grants over the role's,
     wider scope winning. `users_holding` counts them too, so a person given
     an approval also hears about the work.
   - New permission `role.grant` (admin only, via the generated admin row).
   - API `/api/rbac/grants` (list, add/upsert, remove) and
     `/api/rbac/permissions` (the vocabulary for the picker).
   - UI: "Extra permissions" in the person modal (that person), under a
     selected role (that role), and a panel on the Roles tab for any target,
     department and team included, with the full list of extras.
   - Extras only add. Taking a role's own grant away is still a code change.

2. **Important vs Announcements.** Beshoy's tray mixes "needs you" with
   "for your information". Every notification gets `category`:
   `important` when the title asks the reader to act (approval needed,
   costing assigned / to decide, re-costing / re-pricing needed, negotiation
   to review, client approved -> source it, invoice to post / returned,
   expenses to approve, عهدة requests and hand-backs, new client / company /
   supplier requests, mentions, stock alerts, costing completed -> price it),
   `announcement` otherwise. Decided in one place (`notification_category`)
   from the title so all 48 senders are covered; a sender can override.
   - Existing documents classified once (seed), reads classify any stragglers.
   - Drawer and /notifications page get Important / Announcements tabs, each
     with its unread count; the bell badge counts unread Important only; phone
     push goes out for Important only.
   - Refined same day: Important is decided per recipient. Admins hold every
     permission, so each desk fan-out (عهدة approved -> Finance, invoice to
     post, costing completed -> pricing...) also reached them and read as
     theirs. `users_holding` / `get_users_by_role` now return an `Audience`
     whose `fyi` marks admins present only for that reason; for them it is an
     Announcement. Admin-only work (urgent approval, party requests to sign,
     their own approval chain, anything assigned to them) stays Important.
     Stored admin notifications re-classified the same way.
   - Same day: the pricing flag now carries `sales_request.delete` (all);
     Gamal's one-off person grant removed as redundant. In the person modal
     and under a role the extras box comes first and the role's own list is
     collapsed behind a toggle.

## Money inputs step, 2026-10-27

Gamal: re-pricing arrows moved a price by 0.01 (1500 -> 1500.01). 73 number
inputs carry `step="0.01"`. One script in main.html switches them, and any
drawn later, to `step="any"`: any amount is accepted and the arrows move by
whole pounds.

## Quick approval from a notification, and counts per Approvals item, 2026-10-27

Ahmed: an approval that waits on a head or admin should be decidable from its
notification, through the same flow as its approval page; once handled the
notification says Approved / Declined. And the number on the Approvals menu
must say which page it is on.

- Approval notifications carry `action` {kind, id, stage} (only for the
  people the work waits on): urgent sales request (`sales_request_approval`),
  client / company / supplier request (`party_request`), عهدة (`custody`,
  manager or finance stage), expenses (`expense`, manager or finance stage),
  negotiation to review (`negotiation`). 72 stored ones back-filled by code.
- `/get_notifications` adds each action's live `state` (pending, approved,
  declined, cancelled, gone), seen from its stage.
- `GET /api/quick-approvals/<kind>/<id>?stage=` returns the record, and the
  approve / decline URLs, which are the approval pages' own endpoints, so who
  may sign, scopes, required reasons and who is told next are unchanged.
  Finance's stages need a payment method or expense categories: the modal
  shows the record and links to the page instead.
- Tray and /notifications: "Show details" while pending; Approved / Declined
  badge once decided. Modal: details, optional notes (and the amount for a
  manager passing on an عهدة), Approve, Decline with a required reason.
- `GET /api/approvals/waiting-counts`: a count per Approvals menu item
  (expenses, client, company, supplier, sales head, account head, urgent),
  each following its page's rule; the menu badge is their total. Urgent Sales
  Requests (/approvals) added to the menu for its approvers.

## Vacant positions on the org chart, 2026-10-27

Beshoy (voice note): Kerolos, the Marketing Manager, is leaving, so that box
will be empty; under it a Digital Marketing box with two team members today
(not named). Gamal (second voice note, first misread as Beshoy's): Mariam
Magdy and Sarah Gaber, his Account Team Leaders, have nobody under them yet
but may later; should boxes go under them now? Should the chart carry boxes
for positions nobody holds? Ahmed: yes, vacant boxes (not
dummy accounts); deactivate Kerolos now; Digital Marketing is a vacant team
leader.

- `org_vacancy` (role, department, title, reports to a person or another
  vacancy). `user.reports_to_vacancy_id` puts a person under a vacancy on the
  chart; their `manager_id` stays the nearest real person above it, so
  approval chains and scopes keep working while the seat is empty.
- Org chart and PDF: vacancies drawn as dashed "Vacant" boxes; inactive
  people left off. Add / remove a vacancy, and "Fill" one with a person
  (they take its role, department and place; its reports and sub-vacancies
  move under them).
- Person modal: "Reports to" lists vacancies too; an Active switch, so
  someone who leaves is switched off rather than deleted.
- New role `digital_marketing_team_leader` (Marketing, team leader).
- Data (done 2026-10-27): Kerolos inactive (backup in private_backups/kerolos_before_deactivation_20261027.json); vacancies Marketing Manager (under Beshoy) and
  Digital Marketing Team Leader (under it). Seats under Mariam Magdy and
  Sarah Gaber wait on Gamal saying how many.
- Data (done 2026-10-28): Michael Ehab filled the Digital Marketing Team
  Leader seat (so he sits under the vacant Marketing Manager; reports to
  Beshoy until it is filled); Mira Maher and Mariam Osama added as Marketing
  Members under him. Accounts made through /api/users/add with temporary
  passwords handed to Ahmed.

## Group chats, 2026-10-27

Ahmed: three group chats beside the per-request ("code") chats, shown as
headings in the chat drawer: Managers (managers only), Operations (the
operations team only), Sales (sales only).

- Rooms decided on the server, from the person's current place: Managers =
  active people at Executive or Head/Manager level; Operations = the
  Operations department; Sales = the Sales and Account Management
  departments (nobody active sits in Sales itself; Account Management is who
  sells). A person sees and can post only in their rooms; membership follows
  role and department changes with no list to keep.
- `group_chat_message` (room, user, text, time) and `group_chat_read`
  (room, user, last message read) for unread counts.
- `/api/chat/groups` (my rooms, last message, unread), `.../<room>/messages`
  GET / POST (with @mentions, which notify like request mentions),
  `.../<room>/read`.
- Drawer: a "Groups" heading with the rooms on top, "Requests" below; the same
  thread view and composer. The chat badge counts unread group messages too,
  and keeps working for people with no access to request chats.

## Chat like WhatsApp, storage, assignment board, 2026-10-27

Ahmed: chat must be very mobile friendly and work properly in browsers; the
@ list shows only the people in that chat; photos and voice notes as on
WhatsApp; seen / not seen with "who has seen it"; a storage page in GB for
the admin; David wants to see who a leader assigned items to. Gamal (same
day): no total cost / selling / profit for Account Management on Client
Approval; Client Approval collapsible; Sarah's item photos "updated" but did
not change.

- Chat drawer rewritten into `static/js/bg-chat.js` + `static/css/bg-chat.css`
  (was inline in main.html). Desktop: list beside chat. Phone: full screen,
  one pane at a time, back arrow and the phone's back button, composer kept
  above the keyboard (visual viewport), 16px inputs, safe areas. RTL by
  logical properties.
- Members of a chat: a group = its room; a request = everyone who may write
  in it (holds `sales_request.comment`, and either their `sales_request.view`
  scope reaches the owner or they have a part in the request). Same rule now
  guards reading and writing request chats, which had no row check.
  `/api/chat/thread/<t>/members`; `/api/mention-users?thread=` and
  `/api/users/search?request_id=` give members only (drawer and the request
  page's comment boxes).
- Photos: shrunk in the browser (1600px JPEG), checked with Pillow, kept
  under `uploads/chat/<thread>/`. Voice notes: MediaRecorder, tap to record,
  cancel or send, 5 min cap; the server converts to AAC (.m4a) with ffmpeg so
  iPhones play them. `chat_attachment`, served by `/api/chat/media/<id>` to
  the chat's members only. Caption kept; lists show "Photo" / "Voice note".
- Seen: `chat_seen` (thread, user, seen-up-to, when). The drawer marks seen
  only while the chat is on screen (`?seen=1`). Ticks on my messages: one grey
  sent, two grey seen by some, two blue seen by all members. Message info
  (tap the ticks, long-press or right-click my message): seen by with time,
  not seen yet. Group unread counts moved from group_chat_read to chat_seen
  (rows carried over by `chat_media_migration.sql`).
- Storage: `system.storage` (admin), `/admin/storage` and a card on Admin
  Section: uploads by area in MB/GB, database and notifications size, server
  disk used / free.
- Operations board: each request shows who has its items, how many and who
  assigned them, plus how many are not assigned yet; the details panel has an
  "Assigned to" column (assignee, state, by whom, when).
- Client Approval: cost, profit and the money totals hidden, and cost left out
  of the data, for anyone without `sales_item.cost` (Account Management,
  Gamal included). Request cards collapse; header shows pending / approved /
  negotiating / rejected counts; Expand all / Collapse all. Dates fall back
  to the request's creation date (was 1/1/1970).
- Item photos lost on edit: the edit modal uploads a photo at once against
  the item's id, and saving deletes and re-inserts the items, cascading the
  photo away. Both edit routes now carry item files to the re-inserted item
  (same name and type). Sarah's five photos on request 23645 restored.

## Reply to a message; chat button on the operations list, 2026-10-28

- Reply like WhatsApp: swipe a bubble sideways on a phone, the reply arrow on
  hover on a computer, or Reply in the message menu (long press / right
  click; the menu also has Copy and, on my own messages, Message info). The
  quoted message sits above the composer until sent or cancelled (x or Esc);
  the sent bubble carries the quote, and tapping it scrolls to the original.
  Works with text, photos and voice notes.
- Stored as `sales_request_comments.parent_comment_id` (request chats, column
  already there) and `group_chat_message.reply_to_id`
  (`chat_reply_migration.sql`). The server keeps a reply only when the quoted
  message is live in the same chat, and sends a short preview with each
  message (`reply`).
- Operations list: a purple chat button on every request, as on Sales
  Request, with its message count and a red dot for unread mentions of me;
  it opens that request's chat in the drawer. Shown to whoever may write in
  request chats.

## Adding items to an existing request, 2026-10-27

Gamal added "Screen For VIP" to request 17593 (all 11 items costed): the save
said OK and nothing was added.

- Cause: `submitted_items` read `template_instances` / `items`, but the edit
  modal posts `template_fields.instances`. With locked items the route saw an
  empty payload: inserted nothing and reported every locked item as removed,
  still answering success. Now reads all three shapes.
- Items Operations is costing (an open costing assignment) are now locked as
  "out for costing": a sales edit used to delete and re-insert them, which
  cascaded their assignment and proposals away.
- Items added on an edit keep their comment, and Operations gets an
  Important notification "New items on request #N" with the names, linked to
  the operations page; the save message says how many went to costing.
- Gamal's lost test item was not recreated: saving it again goes through the
  normal path (insert, notification, costing).

## @all in chats; chat notifications open the chat, 2026-10-28

- `@all` (or `@everyone`): first entry in the @ list of any request chat or
  group ("Everyone in this chat (n)"). The server expands it to the chat's
  members (the same member rule as the list) minus the sender: each gets the
  usual "... mentioned you" notification (Important), and in request chats a
  mention row, so their unread @ count shows it. Typed by hand it works too;
  an address like x@all.com does not.
- Chat notifications open the chat they came from. Request mentions and
  "New comment on request #N" now link to `/home?chat=sr:<id>` (groups
  already linked to `?chat=g:<room>`); older ones are mapped from the title.
  Clicking one in the bell or on the Notifications page opens the chat panel
  on the current page instead of reloading; a phone push goes to the link and
  the chat opens there. The `chat=` parameter is removed from the address
  once used.

## Stickers and emoji in chats, 2026-10-28

- Smiley button in the composer opens a panel with two tabs. Emoji: about
  250 work-friendly emoji in five groups plus "Recent" (kept in the browser);
  a tap puts it in the text. Stickers: 20 big emoji that send on a tap, and
  the company sticker pack.
- Company pack (`chat_sticker`): anyone adds one with "+" (image shrunk to
  512px in the browser, transparency kept, GIFs untouched, 1 MB cap, checked
  with Pillow) or from a photo in a chat with "Add to stickers" in the message
  menu (only from a chat they can read). Whoever added it, or an admin,
  removes it (long press / right click in the pack); removal hides it from
  the pack, and messages that already carry it keep showing it.
- Sending: `sticker_id` on either message route makes a `chat_attachment` of
  kind `sticker` pointing at the same file. Stickers and messages of only 1-3
  emoji show big with no bubble, as on WhatsApp. Lists show "Sticker".
  `chat_sticker_migration.sql`.

## Sounds and muting chats, 2026-10-28

- Sounds made in the browser (Web Audio, no files), switched on at the first
  tap or key press as browsers require: a two-note chime when a new
  notification reaches the bell (the first load of a page is silent), a short
  pop for a new chat message (softer when that chat is open; nothing for my
  own). At most one sound per 1.5 s.
- On/off per device (kept in the browser): the speaker button in the Chats
  top bar (Message sounds, Notification sounds) and the speaker in the
  Notifications panel header.
- Mute a chat (bell button in the chat header): 8 hours, 1 week or Always;
  Unmute from the same button. Per person, on the server (`chat_mute`,
  `/api/chat/mutes`, `/api/chat/thread/<t>/mute`, `chat_mute_migration.sql`),
  so it follows them across devices. A muted chat: no sound, no pop-up, a
  bell-slash in the list, a grey unread count kept out of the chat badge. An
  @mention (including @all) still notifies, as on WhatsApp.
- Fix found while testing: the first message into an empty chat was treated
  as the chat's first load, so it neither sounded nor scrolled.

## Phone push switched on, 2026-10-28

- `BG_FCM_VAPID_KEY` set in `.env` (Firebase project brandinggate-7c1f6,
  Web Push certificate). Verified end to end with real Firebase: a browser
  gets a device token on its first visit and registers it; a push arrives as
  an in-page pop-up while the site is open and as a system notification when
  it is closed, and the tap opens its link (chats open the chat).
- Fixes found while switching it on: (1) push is now data-only; the old
  payload's `fcm_options.link` rejected our relative links, so every send
  failed, and its notification block would have shown a second copy;
  (2) the first visit waited forever for a token because the service worker
  was still installing; the page now waits for it to be active.
- What reaches a phone: Important notifications only (approvals, costing and
  pricing steps, mentions and @all). iPhone needs iOS 16.4+ with the site
  added to the Home Screen and opened from there once to allow notifications.
- Asking for permission (2026-10-28): the first page after signing in shows
  a "Turn on notifications" card (Allow / Not now); Allow opens the browser's
  own prompt from that tap, which iPhones require. "Not now" asks again after
  3 days, and every new sign-in asks until the person decides. An iPhone in a
  Safari tab (no web push there) is told to Add to Home Screen instead. The
  bell still asks on first tap as before.
- `/add_notification` (notifications written from a page) now pushes its
  Important ones too; it was the one path that never reached a phone.

## Sending a notification to anyone; wider panel, 2026-10-28

- New permission `notification.send` ("Send a notification (and phone push)
  to anyone in the system"): admin and every Executive / Head-level role
  (assistant, sales head, account director, pricing, operations, finance,
  marketing managers, 2D / 3D heads, 3D purchasing). Others can be given it
  from People & Access.
- Notifications panel: a Send button for holders. Pick people (search, or
  one tap for Everyone / a whole department), title (120), message (1000),
  and Important (default on: Important tab + phone push; off: announcement in
  the bell only). The recipient sees who sent it. `POST
  /api/notifications/send`, active people only, at most 300 at a time.
- Notifications panel widened from 460px to 640px (phones stay full width).

## Operations hear everything; app icon badge, 2026-10-29

David asked that Operations get a phone push for every notification, not only
Important ones, and for an unread badge on the Home Screen icon.

- `push_everything_ids(user_ids, link)`: the Operations department (by
  `department.code`), minus anyone who muted the chat the link opens.
  `notify_users` and `/add_notification` push to Important recipients plus
  these. Everyone else is unchanged (Important only).
- `push_to_users` adds `badge` (unread Important count, the bell's number) to
  the data payload; `firebase-messaging-sw.js` calls `setAppBadge` with it;
  `updateNotificationBadge` in `main.html` keeps the icon equal to the bell
  while the app is open, and clears it when nothing is waiting.
- Group chat messages without a mention never were notifications, so they do
  not push; tagged messages and request chats do.
- Tests: `tests/test_push_payload.py` (badge in payload, Operations-only,
  muted chat left out).

## Staying signed in on the Home Screen app, 2026-10-29

The iPhone Home Screen app asked for a password on every open: the login
cookie had no expiry (a browser-session cookie), and iOS drops those whenever
a Home Screen app is closed.

- Login sets `session.permanent`; `PERMANENT_SESSION_LIFETIME` is 30 days,
  renewed on every visit, so only 30 days without opening it signs you out.
  The cookie is `Secure`, `HttpOnly`, `SameSite=Lax`.
- The signing key was a fixed string in `branding_gate.py`, in a public
  repository, so anyone could sign a cookie for any account. It is now
  `BG_SECRET_KEY` in `.env` (random, git-ignored). The change signed everyone
  out once.
- Test: `test_contact_validation` checks the login cookie carries `Expires`
  and `Secure`.

## The job brief in costing, no money, 2026-10-29

David: costing needs everything about the request (title, dates, hotel, hall,
location, setup and dismantle dates...) and nothing about what it sells for.

- `costing_brief(row)`: title, start/end date, priority, description, notes,
  request types and every template field sales filled in (`request_data`),
  labelled from the key ("Booth_hotel_name" -> "Hotel Name"; the type is kept
  as a prefix only when the request has several). A field whose name talks
  about money (`MONEY_FIELD`: budget, price, cost, sell, amount...) is left out.
- `/api/operations/requests/<id>` returns it as `brief`, and no longer sends
  `total_sell`, item `selling_price` or item `total_sell` (the page never
  showed them, but they were readable in the browser). The list API drops
  `total_sell` too.
- `operation_request.html`: `window.opBriefHtml` shows the brief in the cost
  modal's Request Information and in the details view; two columns on phones,
  links open in a new tab.
- Tests: `tests/test_costing_brief.py`.

## The CEO in every chat, 2026-10-29

Beshoy (CEO) must be in every request chat and every group by default, and
cannot be left out.

- New permission `chat.all` (scopeless), held by the admin role ("Admin /
  CEO"), so both admin accounts have it; People & Access can give it to anyone
  else. `chat_everywhere()` = `users_holding('chat.all', include_root=True)`.
- Groups: `chat_rooms_for` returns every room for them and
  `chat_room_members` always includes them, whatever their department.
- Request chats: `chat_members` always includes them, `chat_may_open` lets
  them in, and `/api/chat/sr-list` lists every request for them.
- Membership is rule-based; there is no removal, so nobody can take them out.
  They can still mute a chat for themselves.
- `seed_rbac.py` re-run (109 permissions). Test: `tests/test_chat_everywhere.py`.

## Created by: third column and a quick filter, 2026-10-29

Gamal: in the sales request table (Sales and Pricing, the same page) show
who created each request near the front, and pick a person to see only theirs.

- `sales_request.html`: Created By moved from near the end to the third
  column (after Title); header, colgroup, column definition and the centred
  columns' CSS moved with it.
- New "Created by" picker (searchable, clearable) first in the filter row,
  filled from the people in the table; exact match on the name.
- The Status, Priority, Client and Company filters now find their columns by
  name (`status:name`...) instead of by position, so moving a column cannot
  point them at the wrong one again.

## New request draft (autosave), 2026-10-29

Gamal: a salesperson who pressed Cancel (or the X, or lost the tab) lost the
whole request they were typing.

- `static/js/bg-sr-draft.js`, loaded by `sales_request.html`: the New Request
  form is saved in this browser (localStorage, one draft per user:
  `bgSrDraft:<user id>`) 0.6 s after any change, every 10 s while open, and
  when it closes. "Draft saved <time>" shows in the footer.
- Reopening the form replays the draft: ticks the request types, waits for
  their template sections, adds as many item rows per section, then sets every
  value in page order (keyed by name/id/specific class with numbers removed,
  matched by position). A note says it is back, with "Start fresh".
- A successful save deletes it (`bgSrDraft.clear()` in the add success
  path); drafts older than 7 days are ignored. An empty form never overwrites
  a draft (the page resets the form itself when it opens).
- Not kept: photos and files (a browser cannot store a picked file), and the
  draft stays on that device. Server-side drafts if people switch devices.
- Found while testing: a request with no company failed with MySQL 1366 (''
  into an INT column). `add_sales_request` and `create_request_with_template`
  now store None. Test: `tests/test_add_request_company.py`.

## Cost never reaches Account or Sales, 2026-10-29

Gamal: Sarah Gaber (Account Team Leader) saw item cost on the request details
page. Nobody in Account holds "See item cost"; the page and its APIs ignored
it. Their whole level must never see cost.

- Rule `may_see_cost()`: holds `sales_item.cost` (Operations, admin),
  `sales_item.price` (Pricing) or `finance_txn.approve` (Finance). Also a
  template global.
- One guard, `hide_cost_from_sales` (after_request): every JSON response under
  `/api/sales/`, `/api/sales-requests`, `/api/workflow/`, `/api/client-approval`
  goes through `scrub_cost` for anyone else: keys matching cost/profit/margin
  are removed at any depth (counts like `costed_items_count` stay), and log
  entries about costing are dropped whole (their text carries the amounts).
  Covered: request details, list, timeline and price history, items,
  approval stage.
- Pages: `sales_request_details.html` drops the Total Cost header and the
  Unit/Total Cost tiles; `sales_request.html` drops the Cost column of the
  approval-stage table and the cost lines of the items list, and "Not Priced"
  now reads the sell price only.
- Test: `tests/test_cost_hidden.py`.

## Adding people to chat groups, 2026-10-29

Groups were fixed by rule (Managers: role level <= 1; Operations: the
department; Sales: Sales and Account). Now people can be added by hand.

- `chat_group_member(room, user_id, added_by, added_at)`
  (`chat_group_member_migration.sql`, applied).
- `chat_room_rule_members` (the rule, plus `chat.all`) and `chat_room_added`;
  `chat_room_members` is both; `chat_rooms_for` adds the rooms a person was
  added to.
- Permission `chat.group_members` ("Add people to chat groups, and remove the
  ones added"), given to every Head/Executive role with `notification.send`;
  others from People & Access. `seed_rbac.py` re-run (110 permissions).
- `POST /api/chat/groups/<room>/members {user_ids}` adds (1-100, active only,
  already-in skipped) and tells them ("You were added to the X group", opens
  the group). `DELETE /api/chat/groups/<room>/members/<id>` removes someone
  added by hand; a rule member answers 400.
- `/api/chat/thread/<t>/members` marks `added` per member and `can_manage`.
- `bg-chat.js`: the members sheet shows "Add people" (searchable picker of
  everyone not in the group) and a remove button on added members.
- Test: `tests/test_chat_group_members.py`.

## Photo viewer for the whole site (2026-10-29)

Costing (and everyone else on the home-screen app) could not open a photo:
item thumbnails and photo attachments opened with `window.open` or a
`target=_blank` link, which in the installed app does nothing or leaves the app.

- `static/js/bg-viewer.js`, loaded by `main.html` on every page:
  `bgViewImage(src)` opens the photo full screen over any modal (chat's
  lightbox styles), with Download and Close; tap or Escape closes it and the
  modal underneath stays open.
- No page edits: it wraps `window.open` for photo URLs, catches taps on links
  to photos and anywhere on an `.enhanced-image-thumbnail` (its "View Full"
  strip covered part of the picture). Other files (PDF, Word) open as before.
- Verified at 390px as David on request 23645: thumbnail and attachment open
  the viewer (image loads, 1182px wide), close keeps the costing modal open,
  PDF `window.open` passes through. Suite 810 OK.

## Design Requests (2026-10-28, Gamal; milestone 11)

Behaviour: `docs/PRD.md`, "Design Requests". How:

- **Tables** (`design_request_migration.sql`): `design_request` (header,
  `discipline` 2d/3d, status, designer, who/when per step), `design_request_item`
  (category, title, deadline, description, size H/W/L cm, quantity + unit,
  printing type, duration), `design_request_file` (kind brief/deliverable, an
  uploaded file or a link, optional item), `design_request_log` (history).
- **Rules in `design_workflow.py`** (pure, like `costing.py`): categories and
  which fields each keeps, printing types, units (the sales item list),
  `clean_item()`, and `transition(status, action)`.
- **Permissions** (rbac.py): `design_request.view` (scoped on the requester),
  `.create` (own), `.assign`, `.deliver`, `.approve`, `.operate`.
  - Sales and Account ladders get view at their sales scope and create.
  - Both Design departments get view all and deliver; their heads get assign.
  - New role **Design Manager** (`design_manager`, 2D Design, head level):
    assign and approve, both portals.
  - Operations get operate (sees sent requests only).
  - Gamal keeps Account Director and is given the Design Manager permissions
    from People & Access (user grants), so his approval is recorded as Design's.
- **Routes**: `/design-requests` page; `/design-2d` and `/design-3d` render it
  fixed to their discipline; `/api/design-requests` list/create, `/<id>`
  detail, `/<id>/assign|files|submit|decide|send|cancel`,
  `/api/design-requests/options` (companies, clients, designers). Files under
  `uploads/design/<id>/`, served by `/uploads` when the caller may see the
  request.
- **UI**: `templates/design_requests.html` (list, new-request modal with
  category tabs, detail modal), Arabic strings in `static/i18n/ar.js`.
- **Users**: Mayar Eid (2D Designer, 01050296696), reporting to Gamal.

Recommendation, not built: a **client asset library**. Keep logos and brand
files on the client (or company) record, as files that belong to it, not to a
request. The new-request form then lists that client's assets as tick boxes
("use the saved logo"), and an upload can be ticked "save to this client".
That needs one table (`client_asset`: client, file, label, uploaded by) and
the `/uploads/companies` style access rule. Build when Gamal confirms the
client (not the company) is the right owner.

Shipped 2026-10-28 with the above:
- **Cost-sheet files (David):** a costing proposal's "1 file(s)" on the
  Operations cost modal was plain text, so a photo attached to a proposal
  could not be opened by anyone. Now a button: one photo opens in the viewer,
  several files open as a list. (The Costing desk page already had a link.)
- Browser check note: Chromium does not hand file bytes to Playwright's
  request interception, so uploads through the e2e proxy arrive empty; the
  bytes round-trip is asserted in `tests/test_design_requests.py` instead.

## Discuss a pending approval (2026-10-28, Beshoy; WhatsApp request #2)

On Approvals -> Pending Requests the approver could only approve, reject or
view. Now each card has **Discuss** (prominent on urgent cards, with a count
that turns red while the approver's question is unanswered).

- Thread on the approval (`approval_comment`, `approval_comment_mention`;
  `approval_thread_migration.sql`), since a pending approval is not a sales
  request yet. `GET/POST /api/approvals/<id>/thread`.
- Who: holders of `sales_request.approve`, the requester, the requester's
  manager, anyone tagged with @ (`/api/mention-users`). Everybody else 403.
  New permission `sales_request.discuss_approval` (Sales / Account ladders).
- Notifications: approvers get `/approvals?request=N` (one card, a notice and
  Show all, discussion opened); requester / manager / tagged get
  `/sales_request?approval=N` (discussion opened). The Sales Request page shows
  the requester's own requests waiting for approval with their Discuss button.
- Approve / reject closes it (read-only); approving copies it into the new
  request's comments (`source = 'approval_discussion'`).
- Decisions taken (safer option): the manager is always in the discussion and
  told; an unanswered question **warns** on Approve, it does not block.
- `static/js/bg-approval-thread.js` (one window for everyone), polling 15 s
  open / 30 s badges. Tests: `tests/test_approval_thread.py`.
- Branch `wa-request/pending-discussion`, not deployed (Diab reviews first).
  The two tables are already created in the shared database (additive);
  deploying needs `seed_rbac.py` re-run for the new permission.

## Operations in the chat of the requests they work (2026-10-28, David; WhatsApp request #3)

Operations members could not open a request's chat: they did not hold
`sales_request.comment`, and only the leader and the head did (at 'all').

- `operations_member` gets `sales_request.comment` at 'own'.
- `chat_may_open` and `chat_members` check the **comment** scope instead of
  the view scope. Members read every request at 'all' to cost it; with the
  view scope the grant would have opened every chat. Now a member is in a
  request's chat when `sales_request_audience` has them: costing assignee or
  assigner on it, or already in its thread. Every other role holds comment at
  the same scope as view, so Sales and the rest are unchanged.
- `/api/chat/sr-list` for comment holders lists the same set (comment scope,
  or assigned / assigner, or already posted), so a member's drawer is their
  requests, not every request answering 403.
- The legacy Mongo comment routes (`/api/requests/<id>/comments`, `/add`) and
  `/api/chat/sr/<id>/mark-read` now refuse whoever may not open the chat;
  they never checked the request.
- Decision taken (safer): assigned only, not Operation-wide.
- Tests: `tests/test_operation_request_chat.py` (fails without the fix).
- Branch `wa-request/operation-request-chat`, not deployed. **Deploy order:**
  the code first, then `seed_rbac.py`; seeding before the code would let
  every member into every chat under the old rule.

## The client's answer reaches Operations (2026-10-29, David Osama)

Operations costed items and never heard what the client said about them, and
the cost modal did not show it.

- `notify_ops_of_client_decision(cur, item, decision)` is called from all
  three routes that record a client decision (`/api/client-approval/items/<id>/`
  `approve`, `reject`, `negotiate`; there are no bulk or quick-approval
  variants for the client's answer). It tells the request's costing people
  (`costing_assignment` assignees and assigners, not withdrawn) and every
  active `operations_manager` (by role code: `users_holding` would add
  admins), minus the actor. Link `/operation_request?request=<id>`, category
  announcement, item name and request number/title only: no amounts, no free
  text (feedback and reasons can carry prices).
- Approve already told the whole Operations department (link
  `/approved-items`); those just told are left out of it, so nobody gets two.
- `/api/operations/requests/<id>` items carry `client_status`
  (`not_sent | waiting | approved | rejected | negotiation | recosting`),
  from `client_status_of()`. "Waiting" is priced and still pending, the rule
  the Client Approval page uses; the sell price itself is not sent.
- The cost modal's item header shows it as a chip (`.op-ci-client`, not
  `.ok`/`.warn`, which the toolbar counts as costed). Arabic keys appended.
- Tests: `tests/test_client_feedback_ops.py`; the existing whole-team test in
  `tests/test_operations_requests_batch.py` now asserts one notice per person.
- Branch `wa-request/client-feedback-ops`, not deployed. No schema or RBAC
  change: deploy is a code restart only.

## Whose request it is, and its details, inside the request chat (2026-10-29, David)

Request chats (`sr:<id>`) showed only the request's title and client.

- `/api/chat/sr-list` rows carry `owner_name` / `owner_mobile`
  (`sales_request.owner_user_id`); the drawer shows them as a line under the
  client, and the search matches the owner.
- New `GET /api/chat/sr/<id>/details` (`chat_sr_details`), gated by
  `@perm('sales_request.comment', 'chat.all')` and `chat_may_open` (403
  otherwise): owner, client, company, status, created date / creator, then
  `costing_brief` (title, start/end, priority, description, notes, request
  types, every template field: setup, event, dismantle dates, hotel, hall,
  location, governorate, duration...). No money for anyone: `/api/chat` is
  outside the cost scrubber's prefixes, so `costing_brief`'s `MONEY_FIELD`
  filter is the guard, and the SELECT reads no money column.
- `bg-chat.js`: a "Request details" sheet (members-sheet pattern). Phone:
  tap the header (members are a button inside the sheet). Computer: the new
  info button or the header. The header subtitle now comes from this route
  (client, owner, company, status: the owner early so a phone does not cut it off) instead of `/api/sales/requests/<id>`.
- Tests: `tests/test_chat_request_details.py`.
- Branch `wa-request/chat-request-details`, not deployed. No migration, no
  permission seeding; static files are cache-busted in `main.html`.

## Pending approvals on a phone, and past approvals (2026-10-29, Ahmed for Beshoy)

Beshoy decides urgent requests from the home-screen app at ~390px; the old
cards wrapped the urgent badge, crowded the buttons and hid the details behind
a slide-down. He also had no way to look back at what was decided.

- `/approvals` has two tabs. **Pending**: one card per request with title,
  a coloured "starts in N days" chip (computed from the start date, not the
  stale `approval_reason`), client and company **names**, requester name and
  tappable mobile, dates, duration, types, priority, requested-at; description,
  the reason and the items (qty, unit, given dimensions, note) are one tap away
  in a native `<details>`. Approve / Reject / Discuss share one row.
- **Past approvals**: approved and rejected, newest decision first, with who
  decided (name, not username), when, the notes or the rejection reason, the
  discussion read-only, and "Open request #N" for approved ones. Filter All /
  Approved / Rejected, search (title, client, requester), 20 per "Load more".
- `approval_cards()` builds both lists (parse JSON, name client/company,
  `stamp_person` requester and reviewer, discussion counts), so pending and
  past cannot drift. New `GET /api/approvals/history` (`sales_request.approve`).
- Fixed: titles were pasted into `onclick="approveRequest(id, '${title}')"`,
  so a quote broke the buttons and the title was unescaped HTML. Buttons carry
  `data-id`; every stored value is escaped. Dropped the unused DataTables and
  the second SweetAlert bundle (main.html already loads one).
- `?request=N` still narrows with its notice; when that request was already
  decided the page now says it is in Past approvals instead of "No pending".
- Tests: `tests/test_approvals_history.py`. Branch `wa-request/approvals-history`,
  not deployed. No migration, no seed; deploy is code + restart.

## 2026-10-30 Voice note playback speed (Gamal)

WhatsApp-style speed pill on chat voice notes: tap cycles 1x, 1.5x, 2x, 2.5x.
Shows in place of the mic icon once a note is played. The chosen speed is
remembered per browser (`bg.chat.voiceSpeed`) and applies to every note.
Files: `static/js/bg-chat.js`, `static/css/bg-chat.css`, `static/i18n/ar.js`.

## 2026-10-30 Gamal: request edit blocked; target counted rejected sales

- Edit: a blank end date was sent as '' and MySQL refused it (36 failed saves
  in two days). Both edit routes now store NULL. Older requests missing the
  now-required governorate / venue got a 400 the page showed as "Bad Request";
  the edit form now lists the missing fields and outlines them in red.
- Targets: achieved summed whole requests on request-level approval_status,
  which defaults to 'approved', so client-rejected and unpriced requests
  counted. Now only items the client approved count (item approval_status),
  excluding cancelled and CEO-rejected requests. Q4: Mariam 17,330 -> 0,
  Sarah 114,400 -> 0 (awaiting client).

## 2026-10-30 Gamal: target strip, rejected requests, profile page

- Target strip on Sales Requests showed only people with reports, so team
  leaders with no members yet (Mariam, Sarah) were missing. Now one cell for
  everyone carrying a target at the viewer's level and the level below.
- Rejected / approved items no longer count as "Not costed" / "No price" /
  "to price" in the list stats, Pricing alerts and client-approval counters.
  A request whose items were all rejected shows status "Rejected", with a
  Rejected option in the status filter.
- New `/profile` (any signed-in user, own row only): details, change password
  (current password required, 8+ characters), latest activity from the logs
  (action and request only, no amounts). Menu "Profile" / "Change password"
  link to it. Test: `tests/test_profile.py`.

## 2026-10-30 Design requests, round 2 (Gamal)

1. Brief attachments: pick files more than once (different folders); the
   form keeps a list per item with remove buttons, sent as `files_<n>`.
2. Work per item: each deliverable belongs to an item. Items carry their own
   state (open -> in_review -> changes/approved -> sent). The designer uploads
   and submits one item at a time; the Design Manager approves or returns one
   item at a time; the requester sends the approved items to Operation.
   The request's status is derived from its items (design_workflow.
   request_status) and stored, so the list and filters stay as they are.
3. Job code: the request header takes an optional Sales Request (the job's
   number, which expenses and costing already use). Options list the sales
   requests the requester may see, narrowed to the picked client.
4. Operation sees only the final approved files: each submit stamps the
   item's draft files with a submission number; the final set is the last
   submission of a sent item. An Operation-only viewer gets sent items with
   their final files, no drafts, no earlier rounds, no history; the uploads
   route refuses them any other design file.
Migration: design_request_items_flow_migration.sql (item state columns,
file.submission, design_request.sales_request_id, backfill of request 117).

## 2026-10-30 Costing notices dropped for a text request id

The costing form posts request_id as text. add-costs compared it with integer
ids, so a cost written after the hand-off was not flagged, and the notice
formatted it with %d and failed (4 times on 29 Oct). The route now converts it
once on entry. Test: test_send_to_pricing (string id).

## 2026-10-30 Send part of a request to Pricing; Team Leader sees his team (David)

1. Hand-off per item: `sales_request_items.pricing_sent_at/by`
   (pricing_item_handoff_migration.sql, backfilled from the request's
   hand-off; through a temporary table because the item triggers write
   sales_request). `sales_request.pricing_handoff_at` stays as the first send
   and keeps the request on the Pricing desk.
   `send_items_to_pricing(cur, request_id, item_ids=None)` is the one writer;
   `POST .../send-to-pricing` takes optional `item_ids`; add-costs takes
   `send_to_pricing: true` and sends after the save commits (a refused send
   leaves the saved costs and returns `send_error`).
   Pricing side, per item: summary/list counts use `i.pricing_sent_at`,
   set-prices refuses unsent items, the request detail goes through
   `scrub_unsent_cost` (all cost out, sent items back in), list totals are
   scrubbed while any item is unsent. `mark_cost_changed` flags only when a
   changed item was already sent. Sales "not costed" now also counts costed
   items not yet sent (still Operation's).
   UI: "Update and Send to Pricing", "Send N to Pricing" on the picked items,
   "With Pricing" chip per item, "Still with Operation" and a locked price
   box on the Pricing window (no share-of-total fake cost for those).
2. Team Leader visibility: the operations list and its assignment chips use
   {me + direct reports} for a restricted viewer (as the costing queue
   already did), and `_may_decide_proposal` lets a leader decide his direct
   reports' proposals whoever assigned them (plus the "to decide" badge).
   Cause: David assigned 30738's items straight to Haitham's members.
Tests: test_send_to_pricing (part send, update and send), test_costing
(leader sees and decides for his people).

## 2026-10-30 Item edits until costed, re-costing, expandable items (Gamal)

Cause of "adding an item removed all the others": requests created through the
urgent-date approval stored `request_data` as the raw form payload
(`{instances, flat_fields}`) and wrote no `sales_request_template_instances`
rows, so the edit form opened with zero items (37125, 31318, 40766). The rows
were still in the database; the form just never showed them.

1. Approval path writes the request like the add route: `request_data =
   {request_types, template_fields, template_instances}`, instance rows, and
   items with sell_type, rental_days, dimension_calc and the include flags.
   `request_instances_backfill.py` repairs the existing requests (idempotent).
2. Edits are in place, keyed by the item's id (name as fallback for an old
   page): an item keeps its row, files, costing assignment and proposals.
   New items are inserted, removed open items deleted. Nothing is
   deleted-and-reinserted any more.
3. Lock rule: an item is editable until it is costed (priced and
   client-approved also lock). "Out for costing" no longer locks; whoever
   holds the open assignment is told what changed.
4. Re-costing: a costed or priced item can be changed only as a re-cost
   request (`recost: true`, optional note). The change is applied, cost and
   price are cleared, the item leaves Pricing (`pricing_sent_at` NULL), its
   closed costing assignment reopens, Operations is notified, and
   `recost_requested_at/by/note` mark it until Operations costs it again.
   Client-approved items are refused (they go through negotiation).
   Migration: `item_recost_migration.sql`.
5. UI: edit modal items are collapsible cards built by the same function as
   new items (one item template, not two), with a status chip and a
   "Change and re-cost" button on locked items. The request details drawer
   (Sales and Pricing) shows items as compact rows that expand, with
   Expand all / Collapse all, status chips and the activity flow trimmed to
   the latest entries with "Show all".
Tests: tests/test_item_edit_recost.py.

## 2026-10-30 Add / Edit request form, phone and desktop

One scoped layer (`.sr-form` on both modals, end of the first style block in
sales_request.html) instead of more per-element fixes: white section cards
with a title accent, request types as a compact chip grid (2 columns on a
phone, descriptions hidden), the edit form's "Template Fields" title no
longer borrows the coloured template header class (it rendered as an
unreadable grey bar), template groups as one card with a coloured edge,
item card header as a grid on a phone (toggle, number, stage, actions; name,
quantity and size underneath), width/height/depth on one line, date inputs
held to the screen width on iOS. The edit form's disabled "Request
Template" select is hidden (still posted); company and client take half
the row each in both forms.

## 2026-11-01 Client Approval column width (Ahmed)

The request list sized its columns with a static `<colgroup>` in header order.
Client Approval is moved next to Company at run time (and users can reorder or
hide columns), so the `<col>` widths no longer matched: Client Approval sat in
Priority's 110px slot and its badges wrapped or were cut. The `<colgroup>` is
gone; each column's width comes from its own header (DataTables `width`), which
moves with the column. On desktop Client Approval is `clamp(240px, 16vw,
340px)` and the table width adds the same amount, so the column grows with the
screen; its stage badge and costed/priced line stay on one line. Phones keep
the card view.

## 2026-11-01 Quantity left out of an item's total (Gamal, 44073)

Gamal: "flag matkb + stand" shows 100 pcs at EGP 220 but a total of EGP 220.
Not a calculation fault: the item was saved by Sales on 2026-10-29 with
"Include in Calc" under quantity unticked (`include_qty_in_calc = 0`; it is
ticked by default and the other 13 items have it on), so total = unit price x
days. The details drawer never showed that flag, so the sum looked wrong. It
now says "Quantity not counted in the total" under the item name and "not in
total" in the Quantity tile (same for rental days). The item's numbers are
left as they are: whether 150 / 220 is per piece or for all 100 is Sales'
call; per piece means a re-cost with the box ticked.

## 2026-11-02 Client Approval: Created by, and staying in place after a decision

- `/api/client-approval/items` returns `created_by_name`, `created_by_mobile`,
  `created_by_user_id` per item (from `sr.created_by` through `people_index` /
  `person_of`, since it holds a mobile, username or id), `creators` for the
  dropdown, and filters on `created_by` (a user id) after resolving.
- Page: "Created by" select in the filter row, creator in each request header.
- Gamal (for Sarah): approving bounced her. Each decision reloads the list,
  which emptied the container (page jumped to the top) and rebuilt every
  request table on page 1. `renderItems` now records scroll and each table's
  page, length and search, pins the container height while rebuilding, and
  restores them. Test: tests/test_client_approval_created_by.py.

## 2026-11-02 Add form sent the Edit form's request types (Sarah, WDD)

Sarah got "Please fill in: Production: Delivery Location, Production:
Governorate" on a new Event request with every field filled. The Add and Edit
forms both live on the page and keep their ticks after closing. The Add
submit read `.request-type-checkbox:checked` page-wide, so it sent Event (Add)
plus Production (left ticked in Edit from request 30739), with only the Event
section; the server rightly asked for Production's place fields. Ticking
Production in Add as well then saved 46577 as "Production,Production".
Fix: the Add submit, its required-field check and the title builder read the
Add form only; `collectTemplateFieldsForSubmission(modal)` collects one form's
sections (Edit had the mirror leak) and finds item lists inside that form;
create and both update routes keep each request type once. 46577's type
repaired to "Production".

## 2026-11-02 Targets: month split and Achieved drill-down (Gamal)

- `sales_target.month_amounts` JSON (target_months_migration.sql, applied):
  NULL = even split. `targets.split_months` validates three amounts adding up
  to the quarter; `period_months`, `team_ids` (same visible subtree as
  build_tree). Assign takes optional `months`; an amount sent without months
  resets to even.
- `/api/targets` rows carry `months` [{month, target, achieved}] (team).
- `/api/targets/achieved?period&user_id`: requests behind a row's Achieved,
  scoped by target.view. Page: Achieved is a link to a popup; month line under
  Target; three month boxes in the Set target dialog.
- Test: tests/test_targets_months.py.

## 2026-11-02 Urgent approval also tells Operations team leaders (David)

`notify_urgent_to_costing_leaders`: roles holding `costing.assign` at team
scope (Haitham) get "Urgent Sales Request #..." on admin approval. A leader
could already assign any item to their direct reports and sees unassigned
requests; only the notification was missing. Test in
tests/test_urgent_approval_notifies.py.

## 2026-11-03 Tests run on their own database

The suite ran on live MySQL and rolled back. No data stayed, but MySQL never
returns an AUTO_INCREMENT value, so each run burned a few hundred ids: 15
requests numbered 23645 to 46577. Now `tests/run.sh` drops and re-creates
`branding_gate_test` from a dump of live, then runs the suite with
`BG_DB` / `BG_MONGO_DB` pointing at it. `tests/testdb.py` is the first import
of every test module that touches MySQL or the app, defaults both to the copy
and refuses `BG_DB=branding_gate`. The app reads `BG_DB` (default
`branding_gate`, so the service is unchanged).

Run: `tests/run.sh` (or `tests/run.sh "test_targets*.py"`).

## 2026-11-03 Request numbers from 502

Ahmed chose to renumber the existing requests too. `renumber_requests.py`
(one-off, idempotent) moved the 15 requests to 502-516 in creation order in
one transaction: every foreign key to sales_request, the four request columns
without one (costing_log, sales_request_approvals, design_request,
user_expense_tracking), the chat threads `sr:<id>`, and in Mongo the
notifications' links and "#0NNNNN" numbers (725 rewritten). AUTO_INCREMENT is
517. Rehearsed on branding_gate_test first (reference counts identical, full
suite green), then run on live after a backup in
~/backups/branding_gate/2026-11-03-pre-renumber.*. Old numbers in links people
saved elsewhere (e.g. ?request=44073) no longer open anything.
Map: 23645>502 25442>503 30738>504 30739>505 31318>506 37125>507 40766>508
44073>509 45863>510 45864>511 46217>512 46575>513 46576>514 46577>515 47309>516.

## 2026-11-03: General details in the pricing modal

The Set Selling Prices modal (`templates/sales_request.html`, `renderPriceRequestDetails`)
opens with a collapsible "General Details" panel: title, client, company, request types,
dates, duration, created by, description, then each template instance's fields (place,
governorate, hall, hotel, setup/event dates, map link). Same `/api/sales/requests/<id>`
payload the modal already loads; no money in it.

# Paying supplier purchases by request, 2026-11-03

**Ask (George, Ahmed):** a purchase from a supplier on a request (David costs an
SR item with a supplier, the client approves it) is paid by Finance from a
payment method chosen on that request, and posts to that method's code as the
tree already does: a cash method on its row under 1101 الخزينة, a bank method on
its row under 1102 البنك, against 2101 الموردين (Dr 2101 / Cr 1101|1102).

**Built on what exists:** the purchase is already owed on the supplier's ledger
(`supplier_ledger_entries`, client-approved item cost); the payment is the
existing Supplier Payment (`/api/finance/supplier-accounts/<id>/payment`, which
already takes `sales_request_id`) and `chart_journal` already posts it
Dr 2101 / Cr the method's account.

**New:** `supplier_purchases_by_request` groups the ledger by (SR, supplier):
purchased, paid on that SR, remaining. `GET /api/finance/supplier-purchases`
(`finance_report.view`, optional `supplier_id`). Finance > Suppliers lists
"Purchases by request" (unpaid first), and each supplier statement lists its own;
Pay (`finance_txn.approve`) asks the payment method (shown with its code), amount
(defaults to the remaining), date and reference. A payment against an SR may not
exceed what is still owed to that supplier on it. No money reaches Sales: the
pages are Finance's.

**Still open with George:** whether a purchase should post Dr cost (5101) or
stock (1105) / Cr 2101 when the client approves (today it is owed on the supplier
ledger but not in the journal), purchase VAT (1106), advances (1108).

**Finance chooses the method, not the requester (2026-11-03, Ahmed):** the
Expense Tracking form no longer asks for a payment method. Finance picks it in
the Finance Approval modal ("Paid from", required, shown with 1101 / 1102), the
route refuses an approval without one and stores Finance's choice on the
tracking. Supplier payments by request were already Finance-only
(`finance_txn.approve`).

**Money requests on the home page (2026-11-03, Ahmed for David):** the ways to
ask Finance for money lived only in the navbar balance menu. `home.html` now
opens with "My Money Requests": Request balance (custody, the existing modal),
Submit expense reimbursement (`/expense-tracking`, `expense_tracking.create`),
Spend from my balance (`/my-expenses`, `expense.create`), My requests (the
existing modal), and the balance mirrored from the navbar.

**Moved to the Operations home (2026-11-03, Ahmed):** the section is now
`_money_requests.html`, included by `operation_mainpage.html` only when the
viewer's request goes straight to Finance (`money_direct`: admin, or an empty
`_approval_chain`, i.e. a head under the CEO). Removed from `home.html`; the
navbar balance menu still has the same actions for everyone.

## A cost of 0 is a cost (David, 2026-11-04)

Some items genuinely cost nothing. Saving 0 already went through (the costing
input and `to_amount` accept it), but every "is it costed?" check read 0 as no
cost: `cost_per_item > 0` in the Operations list counts, the request status, the
item lock, the quotation PDF, the Pricing counts and the approved-items list,
and JS truthiness on the Operations, Pricing, Costing and Client Approval
screens. So a 0 item stayed Pending, its cost box came back empty, and Pricing
showed "Awaiting Cost". Now costed means `cost_per_item IS NOT NULL`, and the
request APIs send 0 as 0 instead of null. Selling price still has to be above
0. Test: `tests/test_zero_cost.py`.

### Selling price of 0 too (David, 2026-11-04)

Free items: a selling price of 0 is a price. Priced now means
`sell_per_item IS NOT NULL` (item lock, Pricing stats, submit to client,
quotation PDF, approved-items list), and the API sends 0 instead of null. In
the Pricing window an empty box is "not priced" and 0 is saved like any price
(the baseline `data-original-price` is empty, not 0, for an unpriced item, so
a typed 0 is no longer mistaken for "unchanged"). Set-prices refuses a
negative price. Free items appear on the quotation at EGP 0.

## Urgent-date requests went to the approving admin (Sarah, 2026-11-05)

Requests 523 and 524 were raised by Sarah Gaber, went through the urgent-date
approval, and did not appear in her list. `claim_sales_request` resolved the
approval's `requested_by` by username or name only; Sarah's requests carry her
mobile (01023272888), so nothing matched and the owner fell back to the
session user, the admin who approved (Beshoy Ashaia). The lookup now matches
the mobile too (username preferred, active first). Live repair: 523 and 524
owner set to Sarah (401); a scan of every approved request found no others
(503, 508, 509, 514 carry a number that matches no user and Sarah already owns
them). Test: `test_item_edit_recost.py`
(`test_a_request_raised_under_a_mobile_belongs_to_that_person`).

## Re-cost asks inline, and Operations sees it (2026-11-08)

The "Change and re-cost" confirmation was a SweetAlert over the Edit modal;
Bootstrap's modal focus trap took the focus back from its textarea, so the
note could not be typed. It is now an inline panel inside the item card: what
happens in three steps, the note (focused on open), Cancel and "Unlock and
re-cost". Esc closes the panel only. After confirming, the panel stays as the
item's banner and the note is still editable until Update Request. EN and AR.

Operations: the notice to the Operations desk (David and his team, via
`send_notification_to_role('operation')`) now carries Sales' note, and the
Operations list counts a Sales re-cost (`recost_requested_at`) in
`recost_items_count`, so the request shows "Re-costing" instead of plain
"Not Costed". Test: `test_operations_sees_the_recost_and_its_note`.

## Targets: month by month and a report per person (Gamal, 2026-11-08)

Gamal: see each month, click a person to see every request behind their
number and where their target came from, a detailed report per person, and a
better page. The one `/targets` page serves every department (scoped by the
reporting line), so all of them get it.

Plan:
1. Quarter table: one column per month (achieved of that month's target, %,
   bar; current month marked). Handed down / unassigned move under the target
   as one line, so the table stays readable. Names and Achieved open the
   person's report.
2. `GET /api/targets/person?user_id&period` (target.view, same scope check as
   `/api/targets/achieved`): the person and manager; their row from the same
   `build_tree` (so numbers cannot disagree with the table); month split with
   team and own achieved; where the target came from (the chain of targets
   from the top visible person down, set by, date, note, share of the
   manager's target, only for managers the caller may see); the team under
   them; every request of theirs or their team's in the quarter with approved,
   waiting-on-client and rejected value and its stage (approved total equals
   Achieved); clients by approved value; the year's four quarters.
3. `/targets/person/<id>` page: header, KPI cards (target, achieved, own,
   remaining and needed per remaining month, waiting on client), target path,
   months, team, requests with status filters, clients, year. Print / Save as
   PDF through a print stylesheet. EN and AR.
4. The Achieved pop-up is replaced by the report.
5. Tests: the report's approved total equals the row's Achieved, scope is
   refused outside it, the target path; then e2e screenshots.

## Unticking Days on a costed item did nothing (Gamal, 2026-11-08)

`locked_item_changes` compared name, qty, unit, sale/rent, days, dimensions
and size, but not the Calc ticks (`include_days_in_calc`,
`include_qty_in_calc`). After "Change and re-cost", unticking Days was
therefore no change at all: not saved, not refused, not sent back. Gamal set
the days to 1 instead. Now the ticks are compared, and on a costed or priced
item not yet with the client they apply directly: the same unit cost and price,
totals recalculated by `item_total_cost`, request totals refreshed, Pricing and
Operations told ("Totals recalculated"), no re-cost. In the edit form those two
ticks stay clickable on such an item. On a client-approved item they are
refused like any other change. Days count, quantity and size still go through
re-cost. Edit modal checked end to end (title, description, dates, name, qty,
days, both ticks, size, comment, remove, add; and the tick on a priced item).
Tests: `test_unticking_days_recalculates_without_a_recost`,
`test_a_calc_tick_on_a_client_approved_item_is_refused`.

### Month numbers under the wrong month (Gamal, 2026-11-08)

The month figures were right-aligned (`td.num`) but their headings left-aligned:
`.targets-page table.tgt-table th` outranked `th.num`. Each month's number sat
under the next month's name (Oct's 495,390 read as Nov). Headings and figures
now share the end edge, each month column is ruled off, and month names follow
the page language. Also: `test_pricing_alert` counted every costed unpriced
item; it now uses the endpoint's rule (sent to Pricing, not already decided).

## Supplier accounts under 2101; expenses need a supplier and a document (Ahmed, 2026-11-11)

Ahmed sent two custody expenses: one to Royal Vision showed as "Mohamed
Talha" (the list showed the company, the line the person), one had no
receipt, and the picker showed "Unknown" for suppliers without a company.

- `supplier.account_code` (`supplier_account_migration.sql`): 2101 + serial
  by id, backfilled; `assign_supplier_accounts(cur)` numbers new ones (supplier
  add, party request approval, and lazily on the tree). `supplier_label()` is
  the company, else the person, used by every expense query and
  `/api/finance/suppliers` (now returns `label`, `account_code`).
- `expense_supplier()`: supplier_id from the table or "Transportation"; typed
  names refused on add/update. My Expenses drops "Other".
- Documents: `expenses_without_documents()` checked on submit and at Finance
  (`expense_posting_account()`), last file of a sent expense kept; My Expenses
  requires a file in the form and offers "Add document" on sent lines.
- Finance approval: supplier lines skip the category, post to 2101 with
  supplier and SR (single approve now records the SR too); the list carries
  `supplier_sr` (owed/paid/remaining via `supplier_purchases_by_request`) for
  Finance only; Documents column with thumbnails or "No document".
- Journal: `chart_journal` lines carry `supplier`; supplier ledger purchases
  (client-approved items with a supplier) book Dr 5101 / Cr 2101, openings
  against 3103; items with no supplier are skipped. `chart_tree` puts 2101
  lines with a known supplier on that supplier's row (`sup-<id>`); the side
  "entities" list under 2101 is gone.
- Finance Tree: supplier rows open `openSupplierDetail` (rewritten): XL modal
  from the statement and purchases-by-request endpoints.
- Tests: `test_supplier_expense_accounts.py`; fixtures in
  `test_expense_finance_approval.py` carry a document; the My Expenses page
  test now asserts no typed supplier.
- ponytail: every supplier is listed under 2101 whether or not it moved; filter
  to moved ones if the list gets long.

### Follow-up: suppliers per request (Ahmed, 2026-11-11)

- `/api/finance/suppliers?sales_request_id=` lists every supplier, the ones on
  that request's items first and flagged `on_request`; My Expenses shows them
  as "On this SR" / "Other suppliers" and reloads on SR change
  (`loadSuppliers(srId)`, `wantSupplier` keeps a draft's choice while it
  loads). Ahmed first had it SR-only, then chose "all, the SR's first": any
  registered supplier is accepted.
- Ahmed's two test expenses (EXP-64272, EXP-24557, manager_approved, no files,
  no finance transactions) deleted on request; his 4,000 custody kept.

## Trial balance tab (Ahmed, 2026-11-11)

- `trial_balance(cur, start, end)`: two `chart_tree` passes over the same
  journal, one up to the day before `start` (opening) and one for the period;
  rows in tree order with depth/parent, net balances split to debit/credit.
  `/api/finance/trial-balance?start_date=&end_date=` (finance_txn.view), JSON
  or Excel (`format=xlsx`, `zero=1` keeps zero rows).
- Finance Management tab `trial-balance`: period picker (month / quarter /
  year / custom) computed client side, level filter, fold by group, zero rows
  toggle, Excel, print (prints only this tab).
- Tests: `test_trial_balance.py` (opening + movement = closing, balanced,
  October's closing = November's opening, full history = the tree).

## Client accounts under 1103 (Ahmed, 2026-11-11)

- `client.account_code` (`client_account_migration.sql`): 1103 + serial by id.
  `assign_accounts(cur, table, parent)` numbers suppliers and clients alike;
  called on client add, party request approval, and lazily on the tree.
- Journal lines carry `client` (txn: COALESCE(ft.client_id, sr.client_id);
  invoice: i.client_id); client balances brought forward book 1103 / 3103.
  `chart_tree` puts 1103 lines with a known client on `cli-<id>` rows; the old
  side list of collections under 1103 is gone.
- Finance Tree: client rows open `openClientDetail` (rewritten): XL modal from
  `/api/finance/accounts?client_id=` and the client statement.
- Fix found on the way: the client statement and Client Accounts counted the
  custody leg (111002) of an approved staff expense as a collection when it
  named the client (tadros: 700). A collection is now income posted to 1103;
  pending income still counts unless it is a 1110 custody leg.
- Tests: `test_client_tree_accounts.py`.

## Supplier assignment through Finance, agreed vs actual cost, quick Finance approvals (Ahmed, 2026-11-11)

- `supplier_assignment_migration.sql`: `supplier_assignment_request` (status
  pending_head / pending / approved / rejected / cancelled; item_cost = agreed,
  actual_cost; head_by/at/note), `supplier_assignment_file`;
  `sales_request_items.supplier_cost` (actual, what is owed). The supplier
  ledger owes COALESCE(supplier_cost, total_cost).
- Routes: POST `/api/approved-items/<id>/supplier-request` (approved_item.edit:
  head, team leaders, admin; multipart, documents required with a supplier,
  reason required above agreed), GET `.../supplier-requests`, POST
  `/api/supplier-assignments/<id>/cancel`, head-approve / head-reject
  (approved_item.reassign), `/approvals/supplier-costs` page and
  `/api/supplier-assignments/over-agreed`, Finance list / approve / reject
  under `/api/finance/supplier-assignments` (finance_txn.approve), files at
  `/api/supplier-assignments/files/<id>` (private_uploads/supplier_assignments).
  The direct PUT now only changes dates; a supplier change answers 400
  needs_finance.
- Quick approvals: kinds supplier_assignment (stages head / finance),
  my_expense, finance_txn; custody and expense-tracking Finance stages now
  quick too. Details carry `attachments`, `inputs` (payment method, expense
  account per line) and `approve_body` ("$name" placeholders); main.html fills
  and posts it. Notifications added: My Expenses line reaching Finance (manager
  approve, single and bulk), a transaction waiting for approval, assignment and
  cost requests and their decisions.
- UI: approved_items.html assignment window rebuilt; finance_approvals.html
  Supplier Assignments tab (`?tab=` opens it); supplier_cost_approvals.html;
  Approvals menu entry with its waiting count.
- Tests: `test_supplier_assignment_approval.py`; `test_approved_items.py`
  assigns through request + Finance approval.
- Not covered: sub-item (component) suppliers still save directly; they do not
  reach the books.

## Client invoice Tax ID (Ahmed, 2026-11-11)

- `invoice_tax_id_migration.sql`: `client_invoice.tax_id` VARCHAR(100), unique.
- `client_invoice_post` requires `tax_id`, refuses one already used; the post
  window asks for it. `chart_journal` invoice lines carry it in the
  description; `ledger_entries` invoice/refund rows carry `tax_id` and name it;
  `client_invoice_print.html`, the invoice list and the client report show it.
- Test: `test_invoicing.py` (required, unique, journal, statement, print);
  existing post calls send one.

### Follow-up: request state on item rows; agreed cost hidden from Finance (Ahmed, 2026-11-11)

- `/api/operations/approved-items` adds `assignment_request` (latest non-cancelled
  request when pending_head / pending / rejected); `aiRequestNote` shows it under
  the supplier on cards and table rows.
- Finance's list and quick window drop the agreed cost (`item_cost`,
  `over_agreed`, head note); the head stage keeps it. The head's hand-off
  notification no longer names the agreed figure.

## Finance Approvals page rebuilt (Ahmed, 2026-11-11)

- finance_approvals.html: header with one "paid from" picker, summary boxes
  per kind (fq-card, open their tab), tabs renamed (Staff Expenses first),
  staff expenses as a per-person inbox with row actions, tick boxes and a
  sticky bar (fq-*; `fa-` collided with Font Awesome icon classes), custody
  requests and transactions as rows decided in place. Supplier Assignments and
  Expense Reimbursements kept their logic.
- `/api/finance/pending-approvals` adds for/holds now/manager to custody
  requests, account/payment method/client/supplier/SR to transactions.
- Fix found in the browser pass: My Expenses lines naming an SR that no longer
  exists (renumbered: SR-786, SR-2520) failed to approve on the foreign key.
  `existing_request_id()` books them without the link; the list flags them
  (`request_missing`). Test in `test_supplier_expense_accounts.py`.

## Approve all / Reject all for a request (David, 2026-11-11)

- POST `/api/client-approval/requests/<id>/decide` {decision, feedback}
  (client_approval.decide, the per-item scope rule): `decidable_items` (priced,
  not approved/rejected/in negotiation) locked and decided in one transaction,
  logged per item, stage updated once, `notify_ops_of_request_decision` sends
  one notice (CLIENT_REQUEST_NOTICES).
- client_approval.html: buttons on the request header (`caIsOpen`, CA_GROUPS),
  confirmation with the items and total.
- Fix: the per-item reject read `feedback` but the page sends `reason`; both
  are read now.
- Not done: a batch of mixed per-item decisions still notifies per item.
- Test: `test_client_whole_request.py`.


## Image attachments open in a viewer (Ahmed, 2026-11-11)
- `static/js/bg-file-preview.js`, loaded by main.html after bg-expense-files.js:
  one capture-phase click handler for any `a[target=_blank]` that shows an
  image (an `<img>` inside or an image file name), so every page and the
  receipts pop-up get it without per-page changes. Gallery = image links in
  the same file list (`.bg-xf-grid`, `.sa-files`, `.sc-files`, `.qa-files`,
  `.dr-files`, `[data-preview-group]`) else the link's parent. Esc closes the
  viewer only (captured before SweetAlert). `data-no-preview` opts a link out;
  `window.bgPreviewImage(url, name)` opens one from code.
- PDFs keep the new tab: some file routes serve them as attachments.
- Checked in the browser on the test DB (supplier assignment card, receipts
  pop-up); no unit test, the change is front-end only.


## "Waiting on" on every approval (Beshoy, 2026-11-29)
- `waiting_on(cur, memo, permission=None, subject_id=None, chain=False,
  same_department=False)` in branding_gate.py, next to `_approval_chain`:
  - Returns `{direct, mine, people: [{id, name, role, me}]}`.
  - `chain` uses the requester's reporting line (the same rule the approve
    routes check).
  - Otherwise it uses the desk from `users_holding(permission)` minus the
    admin-only (fyi) ids. `same_department` narrows the desk to the
    requester's department (department heads).
  - With nobody on the desk it falls back to the active root admin (the CEO).
  - `memo` caches the lookups per request.
- Added to every queue row:
  - Custody: waiting-on-me queue, Finance pending-approvals.
  - Personal expenses and reimbursements.
  - `supplier_assignment_rows` (head and Finance stages).
  - Party requests.
  - Negotiations: owner's department, on the line's desk.
  - Sales request approvals.
  - Finance pending transactions.
- The quick-approval details (notification pop-up) get it through
  `record_waiting_on(cur, kind, id)`.
- Front-end: `static/js/bg-waiting-on.js` (loaded by main.html) renders the
  pill via `bgWaitingOn(w)`; each page's row renderer calls it. Arabic
  strings are in ar.js.
- Side fix: `/api/expense-tracking` now returns `user_id`, so reimbursements
  group under their person on Expense Approval.
- Test: `test_custody.py` (line and Finance stage, notification details, CEO
  fallback).

## Journal entries written by hand (George, 2026-12-01)

George asked for Daftra's "add journal entry" screen: any accounts of the
tree, debit and credit, more than two lines, straight to the trial balance.
Ahmed: it lives on the Daily Journal beside Add Income / Add Expense, and the
journal reads in DR / CR.

- Tables (`journal_entry_migration.sql`): `journal_entry` (entry_number
  unique, entry_date, description, reverses_id unique, created_by) and
  `journal_entry_line` (account_id, payment_method_id / supplier_id /
  client_id, debit, credit, memo; a CHECK keeps a line on one side).
- `chart_journal` reads the lines with everything else, so the tree, trial
  balance, ledger, income statement and balance sheet need no change.
  `ledger_entries` and `supplier_ledger_entries` gain a `journal` kind for
  lines on a client or supplier; `chart_journal` skips that kind there so it
  is counted once.
- `journal_accounts(cur)`: postable rows flattened from `chart_tree` (leaves;
  `pm-N`, `cli-N`, `sup-N` under 1101/1102, 1103, 2101). The key is the tree
  row's id; `journal_line_target` turns it back into (account, method,
  supplier, client).
- `post_journal_entry` validates (Decimal, 2 places), numbers the entry,
  writes the lines, and for a line on a payment method updates
  `current_balance` and `payment_method_balance_history` (`adjustment`).
  `reverse_journal_entry` posts the mirror through the same function.
- Routes: `GET /api/finance/journal-entries/accounts`, `POST
  /api/finance/journal-entries`, `POST .../<id>/reverse` on
  `finance_txn.approve` (it posts without a second approval, so it takes the
  approver's permission); `GET .../<id>` on `finance_txn.view`.
- `GET /api/finance/transactions?status=approved` merges entry lines as rows
  (`kind: journal`), honouring the account, method, client, supplier and date
  filters; `type=journal` shows only them.
- Page (`finance_management.html`): Journal Entry modal (`je*` functions),
  the entry viewer with Reverse, Debit / Credit columns on the Daily Journal,
  ledger links to the entry. Arabic strings in ar.js.
- No edit: a saved entry is reversed instead. No period close exists yet.
- Test: `tests/test_journal_entries.py`.

## Finance Approvals for the whole Finance team (Ahmed, 2026-12-01)

- `/finance/approvals` is gated on `finance_txn.view` (was `.approve`): the
  Finance roles and the CEO. The template gets `view_only` when the reader
  holds none of `FINANCE_APPROVAL_PERMISSIONS`; a `fa-view-only` class hides
  every deciding control. The decision routes keep their own gates, and the
  page's read APIs were already on view permissions.
- Menus: Approvals dropdown item (`data-wait="finance"`) for
  `can_view_finance`; the Finance dropdown, the Finance section card and
  `_finance_nav.html` show it on view too.
- `approvals_waiting_counts` adds `finance`: pending transactions, عهدة at
  `pending_finance`, staff expenses and sheets at `manager_approved`, supplier
  assignments at `pending`, each only if the reader holds its permission; 0
  for the admin role.
- `finance_desk(permission)`: the signing desk plus everyone holding
  `finance_txn.view`, the extra people as `fyi` (announcement, no tray
  action). Used at every "came to Finance" notification in place of
  `users_holding`.
- Gap closed: `manager_approve_expense_tracking` told nobody; it now notifies
  `finance_desk('expense_tracking.approve_finance')`.
- Test: `tests/test_finance_team.py`.

## Regular stock through Finance, on 1105 (Ahmed, 2026-12-01)

Ahmed: Item Management's regular (not credit) inventory is money, so it must
reflect on the Finance Tree as مخزون; every inventory transaction is approved
by Finance first, booked debit and credit, and what is owed for it is paid as
any supplier is.

- Table `inventory_movement_request` (`inventory_movement_request_migration.sql`):
  the movement as asked (item, type, quantity, unit cost, supplier, code,
  note), status pending / approved / rejected / cancelled, who asked, who
  decided, and the `inventory_transactions` row written on approval.
- `stock_movement(cur, item, type, qty, unit_cost, ...)` is the one way a
  movement is recorded. A credit item's movement, and one entered by whoever
  holds `finance_txn.approve`, is written at once (the table's trigger moves
  stock). Anything else on a regular item becomes a pending request: stock
  does not move. Used by Stock In / Out, an item's opening stock, and stock
  put in from a sales request.
- A purchase of regular stock names its supplier (opening stock and stock from
  a sales request excepted).
- Finance decides on Finance Approvals, box "Stock movements":
  `GET /api/finance/inventory-movements` (`finance_txn.view`), `POST
  .../<id>/approve|reject` (`finance_txn.approve`). Approving re-checks that
  an out still fits the stock, writes the transaction (an out with no cost
  takes the item's average cost) and tells whoever asked. The Finance team is
  notified through `finance_desk` when a request is filed; it counts in the
  Approvals menu number.
- Whoever asked sees what waits on the item page and the inventory page
  (`GET /api/inventory/movement-requests`) and can withdraw it.
- Books, derived in `chart_journal` from `inventory_transactions` of regular
  items at `total_cost` (`stock_accounts`):
  - purchase with a supplier: debit 1105, credit the supplier's account under
    2101 (through `supplier_ledger_entries`, kind `stock`, so it is on their
    statement and is paid like any purchase);
  - purchase with no supplier (opening stock, and everything entered before
    today): debit 1105, credit 3103;
  - stock put in from a sales request: debit 1105, credit 5101 (its cost was
    already booked on 5101 against the supplier when the client approved);
  - stock out / sale: debit 5101, credit 1105;
  - return to supplier: debit the supplier (or 3103), credit 1105;
  - adjustment (adds stock): debit 1105, credit 5102;
  - transfer: nothing, the stock stays ours.
- History is not rewritten: the 16 purchases already entered (EGP 1,127,590,
  none with a supplier) appear on 1105 against 3103 on their own dates.
- Test: `tests/test_inventory_finance.py`.

