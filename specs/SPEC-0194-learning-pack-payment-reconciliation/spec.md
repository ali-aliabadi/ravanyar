---
id: SPEC-0194
title: Review unmatched live learning pack payments
status: draft
goal: 4
data: identifying
---

# Review unmatched live learning pack payments

Supports capabilities 8 and 21. An administrator can reconcile a verified live
pack payment that did not grant a lesson. Only this open review can expose the
payment reference.

## Acceptance criteria

- List paid cases awaiting review and label the live and sandbox modes.
- Opening a live case requires an active administrator and writes an access log
  for the buyer. Return only the opaque purchase ID, amount, reference and time.
- Completing review records the administrator and time, removes the case from
  the queue and closes administrator access to the reference.
- Review does not grant a lesson or initiate a refund. The buyer retains the receipt.

## Data

- **Stored:** Reviewer account ID and review timestamp. The access log records
  who accessed whose payment record and when.
- **Encrypted:** The reference and purchased offer remain encrypted with the
  buyer's key and row-specific associated data.
- **Access:** The owner reads the receipt. An administrator can open a verified,
  unmatched, live payment only while it awaits review.
- **Consent:** This uses the payment evidence from the buyer's accepted checkout.
- **Retention:** Existing purchase erasure and audit retention apply.
- **Sent outside:** None.
