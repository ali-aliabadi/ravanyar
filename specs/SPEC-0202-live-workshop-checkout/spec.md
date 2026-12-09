---
id: SPEC-0202
title: Bind live workshop checkout to a seat and merchant
status: draft
goal: 4
data: identifying
---

# Bind live workshop checkout to a seat and merchant

Supports capabilities 2 and 9 and the shared booking and payment requirement.
Use the launch-only ZarinPal transport for workshop seat reservations with
the same price, capacity and participation checks already used in sandbox.

## Acceptance criteria

- The server chooses the workshop gateway mode. Each hold stores its mode and
  live merchant fingerprint. Existing checkout rows keep their sandbox semantics.
- A live request applies the existing published workshop, exact amount and
  participation revision checks. Existing holds cannot switch gateway accounts.
- A paused live checkout can still verify through its original merchant. Only
  timely verification confirms an available seat. Late payments go to review.
- The shared return route accepts exactly one checkout identifier and routes
  workshop confirmation or cancellation to the private workshop receipt.

## Data

- **Stored:** Gateway environment and the live merchant's keyed fingerprint.
  Existing seat hold, participation consent and receipt retention apply.
- **Encrypted:** Payment amount, authority and reference remain encrypted with
  the buyer's account key and the checkout location.
- **Access:** Only the authenticated buyer may start, reopen or verify a checkout.
- **Consent:** The buyer confirms the price and current workshop participation rules.
- **Retention:** Existing account and workshop erasure apply.
- **Sent outside:** Merchant configuration, amount and opaque callback ID go to ZarinPal.
