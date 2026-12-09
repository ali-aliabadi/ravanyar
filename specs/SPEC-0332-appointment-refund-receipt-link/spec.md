---
id: SPEC-0332
title: Find the refund review receipt from a cancelled paid appointment
status: draft
goal: 1
data: identifying
---

# Find the refund review receipt from a cancelled paid appointment

Clients can open the refund review for a specific cancelled paid appointment
from their private booking history. This supports payment and cancellation in
MVP capability 2.

## Acceptance criteria

- Eligible paid cancellations in private booking history link to the matching receipt.
- Booked, moved, unpaid and sandbox appointments omit the link. Another account cannot obtain it.
- The live checkout confirmation explains how to find the refund review after an eligible cancellation.
- Opening a receipt leaves the existing consented request flow in control of submission.

## Data

- **Stored:** Nothing new. The history checks the existing receipt and cancellation.
- **Encrypted:** The booking history returns an opaque receipt ID and does not read the encrypted payment reference.
- **Consent:** Opening the receipt does not register a review request. Submitting it uses the existing separate consent.
- **Retention:** Existing booking, receipt and account retention rules continue to apply.
- **Access:** The link appears only for the client who owns both the receipt and appointment.
- **Sent outside:** Nothing. The new action stays inside Ravanyar.
