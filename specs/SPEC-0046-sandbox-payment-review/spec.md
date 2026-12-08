---
id: SPEC-0046
title: Track operator review of unmatched sandbox payments
status: draft
goal: 1
data: identifying
---

An administrator can find verified sandbox payments that did not create a booking and
acknowledge that they reviewed them. The client’s receipt shows whether review is pending
or acknowledged. Reviewing does not change the payment, booking, or refund status.

## Acceptance criteria

- [ ] Only administrators can list or acknowledge the sandbox reconciliation queue.
- [ ] The queue includes verified unmatched payments and exposes only the opaque checkout ID, amount and verification time.
- [ ] Acknowledgment records the administrator and time without changing the booking or payment state.
- [ ] The owner can see acknowledgment on their own receipt. The queue works while the sandbox gateway is disabled.

## Data

- **Stored:** The existing checkout holds an optional reviewer ID and time.
- **Encrypted:** Existing authority and payment references stay encrypted. The review queue never opens them.
- **Consent:** Booking payment consent and checkout behavior are unchanged. Acknowledgment does not contact the provider.
- **Retention:** Review status follows the checkout. Account keys and encrypted references retain their existing deletion behavior.
- **Access:** The restricted queue shows operational metadata. Only the receipt owner can view its payment reference.
- **Sent outside:** Nothing is sent outside Ravanyar during review.
