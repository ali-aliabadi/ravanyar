---
id: SPEC-0205
title: Retain cancellation history for paid workshop seats
status: draft
goal: 4
data: identifying
---

# Retain cancellation history for paid workshop seats

Supports capability 9 and the shared booking and payment requirement. The
buyer's receipt records a cancellation independently of the reusable seat row.

## Acceptance criteria

- Cancelling a booked live-paid seat marks its own verified receipt. An
  organizer withdrawing a future workshop marks active paid seats from that workshop.
- Rebooking a seat keeps the earlier receipt's cancellation date. Pending
  payments and already cancelled receipts retain their original state.
- The cancellation date is private to the buyer and does not change the
  gateway payment status. It is available as evidence for a later refund review.

## Data

- **Stored:** Cancellation timestamp on an existing paid checkout.
- **Encrypted:** Existing buyer-key payment storage is unchanged.
- **Access:** Only the buyer reads the receipt.
- **Consent:** Cancellation uses the existing client or organizer action.
- **Retention:** The timestamp follows the existing receipt erasure.
- **Sent outside:** None.
