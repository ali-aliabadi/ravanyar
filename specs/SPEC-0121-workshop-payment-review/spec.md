---
id: SPEC-0121
title: Review unmatched workshop sandbox payments
status: draft
goal: 4
data: identifying
---

Admins can acknowledge sandbox workshop payments that were verified without
reserving a seat. The buyer can see when that review was acknowledged.

## Acceptance criteria

- [ ] Only admins can list and acknowledge unmatched verified attempts.
- [ ] The queue displays the opaque attempt ID and verification time where known.
- [ ] Acknowledgment records a time once and removes the item from the queue.
- [ ] The buyer's receipt shows acknowledgment and retains its review state.
  Nothing grants a seat, issues a refund or contacts the sandbox.

## Data

- **Stored:** Verification and acknowledgment timestamps on the existing checkout.
- **Encrypted:** Existing quote and gateway data remain sealed with the buyer's key.
- **Consent:** The buyer already accepted checkout. No new sharing is initiated.
- **Retention:** Review follows buyer erasure and checkout retention.
- **Access:** Admins see queue metadata. Only the buyer reads the private receipt.
- **Sent outside:** Nothing.
