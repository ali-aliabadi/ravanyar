---
id: SPEC-0172
title: Bind live appointment checkout to the confirmed price and provider
status: draft
goal: 1
data: identifying
---

# Bind live appointment checkout to the confirmed price and provider

Supports capability 2. Adds the server-side live appointment checkout using the
[ZarinPal payment contract](https://www.zarinpal.com/docs/paymentGateway/connectToGateway).
Production activation and the live user interface require the launch settings and
return path.

## Acceptance criteria

- Live checkout requests require the price a client has just confirmed. The server
  compares it to the amount on the held slot under its existing reservation lock.
- The checkout records which provider environment issued its authority. Older
  checkouts remain sandbox records. Verification only uses a checkout's saved environment.
- Server-side verification and finalization retain the existing rules for expired
  holds, reconciliation and duplicate callbacks. Sandbox purchases cannot confirm
  a live booking or enter its reporting totals.
- Direct booking cannot bypass checkout on a payment-enabled deployment.
- The executable production settings keep live appointment checkout deactivated
  until the deployment and user interface are added.

## Data

- **Stored:** A fixed sandbox/live environment and, for live payments, a keyed merchant
  fingerprint on the existing checkout. Current and historical merchant values cannot
  be substituted for each other during verification.
- **Encrypted:** Authority and receipt values remain sealed under the client account
  key. Blind indexes separate provider environments.
- **Access:** Only the checkout owner can start or verify it. The review queue still
  sees only payment metadata for unmatched transactions.
- **Consent:** The start endpoint checks the client's explicitly confirmed gross price
  in rials before creating a live checkout.
- **Retention:** The existing deletion and receipt policies apply.
- **Sent outside:** Fixed provider hosts receive the required merchant, amount,
  generic description, opaque callback ID and authority. No card or care details.
