---
id: SPEC-0210
title: Check out a marketplace order with launch-gated ZarinPal payments
status: draft
goal: 4
data: identifying
---

# Check out a marketplace order with launch-gated ZarinPal payments

Supports capability 6. A buyer can accept the saved cart price before opening
the enabled live checkout. The buyer can reopen the receipt without starting
a second payment against the draft.

## Acceptance criteria

- Live checkout requires launch configuration and an explicit marketplace
  switch. The buyer accepts the saved amount. Stale listings or prices fail
  before contacting the gateway.
- Only the draft owner can begin, resume or verify the payment. A pending
  receipt is bound to its gateway mode and live merchant.
- The callback routes to the receipt. Verification uses the saved total and
  authority. Late verification or changed availability goes to review.
- Historical test receipts use the existing sandbox routes. Live receipts
  stay out of the simulated delivery queue. No physical fulfillment starts
  from a gateway return.

## Data

- **Stored:** Order draft ID, gateway mode, keyed merchant fingerprint,
  encrypted payment fields and the existing payment status and timestamps.
- **Encrypted:** Cart snapshot, gateway authority and receipt reference use
  the buyer's key and existing row-bound associated data.
- **Access:** The buyer can read their own receipt. Existing staff review can
  read minimal review metadata. No storefront or seller access.
- **Consent:** Buyer explicitly confirms the quoted amount before opening ZarinPal.
- **Sent outside:** ZarinPal receives the amount, a callback with the opaque
  checkout ID and a generic description. Verification uses its authority.
- **Retention:** Existing account deletion removes draft and payment rows.
  Verified financial retention remains a launch operations decision.
