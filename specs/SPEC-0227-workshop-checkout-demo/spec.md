---
id: SPEC-0227
title: Demonstrate priced workshop registration without a gateway
status: draft
goal: 4
data: identifying
---

Allowlisted clients can accept participation rules and demonstrate booking
a seat for a priced workshop in the pre-launch environment when a workshop
gateway is unavailable.

## Acceptance criteria

- [ ] Only an allowlisted pre-launch client can use the synthetic checkout.
- [ ] The checkout validates the current publication, quoted amount,
  rules version, and available capacity.
- [ ] Repeating a confirmation returns the existing demo receipt.
- [ ] A demo receipt is marked and has no payment reference or refund.
  Canceling the registration frees the seat and records the cancellation.
- [ ] Ordinary checkout follows the existing payment verification rules.

## Data

- **Stored:** A synthetic receipt attached to the existing workshop and test account.
- **Encrypted:** The quoted amount uses the client's established receipt encryption.
- **Access:** Only the test client reads the checkout receipt. Organizers retain existing registration scopes.
- **Consent:** The client explicitly confirms the amount and current participation rules.
- **Sent outside:** None.
- **Retention:** Existing receipt retention and test account deletion apply.
