---
id: SPEC-0204
title: Audit review of unmatched live workshop payments
status: draft
goal: 4
data: identifying
---

# Audit review of unmatched live workshop payments

Supports capability 9 and the shared payment requirement. An administrator can
read the payment reference for a verified live payment that could not reserve a
seat and close the case after review.

## Acceptance criteria

- The workshop queue labels live and sandbox payments. Only an open, verified
  live case can expose a reference to an active administrator.
- The reference view returns the opaque checkout ID, amount, reference and
  verification time. It writes an access log.
- Completing review records who closed the case, removes it from the queue and
  closes staff reference access. The buyer retains the original receipt.
- The review action records a decision without moving funds or making a reservation.

## Data

- **Stored:** Review timestamp and the administrator account ID.
- **Encrypted:** The amount and reference remain encrypted with the buyer's key.
- **Access:** The buyer owns the receipt. Only active staff can open an eligible
  live payment case.
- **Consent:** The buyer accepted workshop checkout and its price.
- **Retention:** Existing receipt and audit retention apply.
- **Sent outside:** None.
