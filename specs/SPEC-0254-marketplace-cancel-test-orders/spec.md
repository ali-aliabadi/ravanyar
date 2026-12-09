---
id: SPEC-0254
title: Cancel a simulated marketplace order before dispatch
status: draft
goal: 4
data: identifying
---

An allowlisted staging buyer can cancel their own simulated order
while it is waiting for dispatch. The original receipt shows when
it was cancelled. The delivery queue stops offering it for dispatch.

## Acceptance criteria

- [ ] Only the owning allowlisted client can cancel a demo order.
- [ ] Once dispatch starts, cancellation is unavailable. Concurrent
  cancellation and dispatch cannot both take effect.
- [ ] Retrying a successful cancellation preserves the original time.
- [ ] The receipt remains available. Cancelled demo orders do not reach
  the delivery queue or alter gateway payment state.

## Data

- **Stored:** One cancellation timestamp on the existing synthetic receipt.
- **Encrypted:** No new identifying or clinical fields. The receipt's existing protected snapshot is unchanged.
- **Consent:** The buyer confirms cancellation on the receipt page.
- **Retention:** Retained with the synthetic receipt, subject to the existing order and account deletion behavior.
- **Access:** Only the owning buyer sees the receipt. The staff queue excludes cancelled orders.
- **Sent outside:** None. No gateway or fulfillment provider is called.
