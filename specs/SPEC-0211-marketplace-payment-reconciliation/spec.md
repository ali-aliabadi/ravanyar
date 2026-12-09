---
id: SPEC-0211
title: Reconcile verified marketplace payments awaiting review
status: draft
goal: 4
data: identifying
---

# Reconcile verified marketplace payments awaiting review

Supports capability 6. Staff can match a verified live payment that could
not become an order to its gateway receipt.

## Acceptance criteria

- A signed-in administrator can open the amount, verification time and
  reference of an open live review case. Reading the details is audited.
- Active, completed, sandbox and closed cases do not reveal a live reference
  to staff. The queue carries only case metadata. Buyers keep their receipts.
- Closing the case records the staff reviewer and removes it from the queue.
  Repeated closure retains the first reviewer and date.
- Reconciliation has no gateway call and does not change payment or delivery
  status.

## Data

- **Stored:** The review close time and administrator ID. Existing encrypted
  amount and reference remain under the buyer's key.
- **Encrypted:** The immutable cart snapshot and the gateway reference remain
  encrypted with row-bound associated data.
- **Access:** Only administrators can read the reconciliation details while
  the case is open. The buyer keeps their own separate receipt access.
- **Consent:** Uses the existing payment acceptance for purpose-limited support.
- **Sent outside:** Nothing. A staff view shows only the amount, verification
  time, reference and case ID.
- **Retention:** Existing account deletion removes purchase data. A deleted
  administrator is removed from the reviewer association.
