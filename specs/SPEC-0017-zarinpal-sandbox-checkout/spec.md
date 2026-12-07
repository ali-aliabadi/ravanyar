---
id: SPEC-0017
title: Verify ZarinPal sandbox payment before confirming a new booking
status: draft
goal: 1
data: identifying
---

## Problem

Ravanyar currently confirms a booking immediately. The payment option in mock staging does
not contact a gateway or verify a transaction.

## Outcome

With ZarinPal sandbox enabled, the server holds a time for ten minutes, sends its server-priced
amount in Iranian rials to the sandbox, and opens the gateway. After return, the owner's app
requests server-side verification. A confirmed sandbox transaction creates one booking and
shows its reference. A verified payment that cannot be matched to the original hold is retained
for operator review and does not book another time.

## Scope

New reservations in pre-launch on the fixed ZarinPal sandbox host. Existing bookings and moves
keep their current flow. Production charges, automated refunds, and a settlement or reconciliation
dashboard require separate work.

## Acceptance criteria

- [ ] A server-held slot is excluded from direct booking, rescheduling into it and therapist removal.
- [ ] A gateway request uses the server's price, fixed sandbox endpoint and configured callback.
- [ ] A browser return cannot confirm a booking. Server verification is bound to the stored amount
  and authority, and repeating a verified callback returns the same booking and reference.
- [ ] Sandbox remains unavailable off pre-launch. Direct new bookings continue when it is disabled.
- [ ] An expired, unusable or lost hold never creates a second booking or discards a verified reference.

## Data

- **Stored:** Checkout UUID, linked account and slot, amount in rials, hold deadline, state, provider-issued
  payment authority and reference, and the resulting booking ID. No card, name, phone or session content.
- **Encrypted:** The provider authority and reference are sealed under the client's key and
  bound to their row and field. Unique constraints use keyed hashes. The authority is exposed
  only in the owner's gateway redirect. No clinical fields are in the checkout table.
- **Consent:** The client explicitly starts the sandbox checkout after choosing an appointment and seeing the amount.
- **Retention:** Operational checkout metadata remains available. Account deletion releases the
  slot hold, destroys the key to both gateway values and revokes access to the checkout.
- **Access:** Only the signed-in checkout owner can initiate and verify the user's checkout; no public payment status endpoint.
- **Sent outside:** Merchant ID, amount, generic description, opaque callback URL and provider authority. The gateway receives no profile or clinical content.
