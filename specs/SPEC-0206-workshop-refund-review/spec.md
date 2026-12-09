---
id: SPEC-0206
title: Request a refund review for a cancelled paid workshop seat
status: draft
goal: 4
data: identifying
---

# Request a refund review for a cancelled paid workshop seat

Supports capability 9 and the shared payment and cancellation requirement.
The buyer can ask staff to review a cancelled live-paid seat from its receipt.

## Acceptance criteria

- The buyer can request review only for an owned live payment with a recorded
  seat cancellation. The buyer accepts the current review notice and can
  withdraw the request before staff finish it.
- An active request appears in the workshop payment review queue. Opening
  the reference is audited. Completing or withdrawing review closes staff access.
- Repeating a request keeps the original timestamp. Review records the
  outcome on the original receipt and changes neither the booking nor the payment.

## Data

- **Stored:** Review request time and the version of its notice.
- **Encrypted:** Existing paid receipt and buyer-key storage apply.
- **Access:** The buyer manages the request. Staff see price, time and reference
  only while the current request is active and unreviewed.
- **Consent:** A separate, versioned notice names the evidence shared with staff.
- **Retention:** Withdrawal clears the request metadata. Receipt erasure applies.
- **Sent outside:** None.
