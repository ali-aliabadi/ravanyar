---
id: SPEC-0193
title: Present launch-only learning pack checkout to clients
status: draft
goal: 4
data: identifying
---

# Present launch-only learning pack checkout to clients

Supports capabilities 8 and 21. A client can confirm the published offer, pay
through ZarinPal and return to the same purchase receipt. Keep testing and live
payment destinations separate.

## Acceptance criteria

- Show the live purchase button only when the server enables it for the reviewed
  offer. Show the price, edition and access duration before leaving Ravanyar.
- Allow navigation only to the permitted HTTPS host and authority format for the
  checkout environment.
- A successful return checks the payment through the private receipt API.
  Cancellation shows the receipt without requesting verification. The buyer can
  check again if the provider has not confirmed payment.
- Label sandbox receipts explicitly. Keep paid lesson access tied to the same
  verified purchase. A disabled live checkout continues to show existing receipts.

## Data

- **Stored:** No additional browser storage or server fields.
- **Encrypted:** Existing client-key protection and TLS cover payment data.
- **Access:** The owner can reopen, verify and read a receipt.
- **Consent:** Explicit confirmation shows the edition, amount and access term.
- **Retention:** Existing receipt retention and erasure apply.
- **Sent outside:** The browser opens the approved ZarinPal authority URL on confirmation.
