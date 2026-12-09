---
id: SPEC-0189
title: Confirm pack checkout prices and reopen unexpired payments
status: draft
goal: 4
data: identifying
---

# Confirm pack checkout prices and reopen unexpired payments

Supports capabilities 8 and 21. Bind a sandbox learning-pack checkout to the
displayed price and let the buyer reopen the same pending checkout from its receipt.

## Acceptance criteria

- Reject a displayed price that differs from the reviewed edition's current price
  before requesting a gateway authority. Existing clients can omit the price field.
- The buyer can reopen a pending, unexpired checkout scoped to the same reviewed
  edition. The browser receives the original sandbox gateway link.
- A disabled gateway, stale offer, expired checkout or different account cannot
  reopen the link. The owner can still view their receipt and existing verification state.

## Data

- **Stored:** No new fields. The existing encrypted quote and authority identify the payment.
- **Encrypted:** Existing client-key storage and TLS transport apply.
- **Access:** Receipt owner only, after explicit action. Responses are non-cacheable.
- **Consent:** The displayed amount is confirmed during checkout. Resuming keeps that quote.
- **Retention:** The original checkout deadline still applies.
- **Sent outside:** Resuming uses the existing provider browser link without a new payment request.
