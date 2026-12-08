---
id: SPEC-0098
title: Keep a verified sandbox receipt linked when a client moves an appointment
status: draft
goal: 1
data: identifying
---

A client who moves a sandbox-paid appointment to an available slot with the same
therapist keeps the existing receipt. The verified amount, reference and original
checkout slot stay fixed.

## Acceptance criteria

- [ ] A successful move assigns the existing checkout to the replacement booking in
  the same transaction as the move. A failed move keeps the original link.
- [ ] Verifying the already paid checkout after a move returns the current booking
  and existing reference without requesting a new payment or calling the gateway.
- [ ] The payer can see the current confirmed slot on the private receipt. Cancelling
  the booking clears the confirmed slot from the view while preserving the receipt.
- [ ] Moving an earlier booking continues to work when it has no connected checkout.

## Data

- **Stored:** No new fields. The existing verified sandbox checkout references the
  current booking. It still keeps the original paid slot.
- **Encrypted:** Existing application encryption for the gateway identifiers.
- **Consent:** The payer explicitly confirms the appointment move in the existing flow.
- **Retention:** The existing receipt and booking retention rules apply.
- **Access:** Only the payer sees their own receipt and current slot.
- **Sent outside:** Nothing during a move or receipt read.
