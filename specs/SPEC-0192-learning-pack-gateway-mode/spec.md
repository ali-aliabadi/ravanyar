---
id: SPEC-0192
title: Separate sandbox and live learning pack payments
status: draft
goal: 4
data: identifying
---

# Separate sandbox and live learning pack payments

Supports capabilities 8 and 21. Use the existing ZarinPal transport for the
learning-pack API with a launch-only switch, a pinned merchant, and an explicit
browser return destination. The current staging purchase flow remains sandbox.

## Acceptance criteria

- Every learning-pack payment binds its gateway environment at creation. A live
  payment also binds the current merchant fingerprint. Existing rows remain sandbox.
- Verify or resume using the stored environment and merchant. A paused live checkout
  can still be verified through its original merchant. The client cannot select a gateway.
- Live checkout requires the reviewed edition and exact displayed amount. A late or
  stale verified purchase retains its receipt for administrative review.
- The browser return accepts one known purchase ID and strips supplied provider data.
  The existing appointment return and sandbox flows retain their own destinations.
- Live initiation is disabled by default and refused during pre-launch.

## Data

- **Stored:** Payment mode and the live merchant's keyed fingerprint. Existing
  receipt and checkout evidence follow the established purchase storage and erasure.
- **Encrypted:** The offer, gateway authority and payment reference use the buyer's
  existing key and location binding.
- **Access:** The authenticated owner starts, reopens or verifies a payment.
- **Consent:** The owner explicitly accepts the displayed purchase amount.
- **Retention:** No browser return value is stored as evidence of payment.
- **Sent outside:** Amount, currency, merchant configuration, and a fixed callback
  with an opaque checkout ID go to ZarinPal.
