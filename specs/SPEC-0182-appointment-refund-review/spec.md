---
id: SPEC-0182
title: Request refund review for a cancelled paid appointment
status: draft
goal: 1
data: identifying
---

# Request refund review for a cancelled paid appointment

Supports capability 2. Give clients a way to ask payment support to review a
verified live payment after an appointment is cancelled. Show the review status
on the original receipt. The review workflow records no gateway refund action.

## Acceptance criteria

- Only the receipt owner can submit a request for a verified live payment
  associated with a cancelled appointment. The owner accepts the current
  payment-support notice and can withdraw the request while it is open.
- The request appears in the appointment payment review queue. Authorized
  staff can open the reference through the existing audited reconciliation
  endpoint, see the reason it is queued, and record that review is complete.
- Completing or withdrawing review retires staff access to the gateway
  reference from this workflow. Deleting the client account also ends access.
- A review leaves the receipt amount, captured payment status, and cancelled
  booking unchanged. Repeated submissions and acknowledgements are safe.

## Data

- **Stored:** The request time and notice version on the existing checkout.
  The prior review timestamp and reviewer ID record completion.
- **Encrypted:** The payment reference stays encrypted with the receipt owner's data key.
- **Access:** The owner can manage their request. A scoped admin detail read
  reveals payment amount, time, and reference, and writes an access audit.
- **Consent:** The owner accepts and can withdraw the versioned sharing notice.
- **Retention:** Withdrawal clears request metadata. Erasure clears the metadata
  and removes the data key. The review audit follows receipt retention.
- **Sent outside:** The feature makes no request to a provider.
