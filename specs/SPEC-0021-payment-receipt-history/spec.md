---
id: SPEC-0021
title: Reopen verified sandbox payment receipts
status: draft
goal: 1
data: identifying
---

## Outcome

The client can reopen a verified sandbox payment from their appointment screen. Each receipt
shows the amount in Iranian rials, checkout or verification time, provider reference, and whether
the original appointment was booked or the payment requires review. Late verified payments can
have a receipt without an appointment. Sandbox receipts are visibly labeled as test payments.

## Acceptance criteria

- [ ] Pending and failed attempts do not have a receipt.
- [ ] The owner can reopen a verified receipt, including after a gateway configuration change.
- [ ] Receipt reads do not call the gateway. Other clients and therapists cannot read them.
- [ ] A receipt needs no private profile, card or clinical data to display.

## Data

- **Stored:** Verification time alongside the existing checkout and encrypted provider reference.
- **Encrypted:** The receipt reference uses the existing checkout record's client key and location.
- **Consent:** The record follows the existing explicit decision to start and verify payment.
- **Retention:** Existing account key deletion ends access to the receipt.
- **Access:** Owner only. Receipt detail is non-cacheable and audited under booking access.
- **Sent outside:** No receipt request is sent to ZarinPal or another third party.
