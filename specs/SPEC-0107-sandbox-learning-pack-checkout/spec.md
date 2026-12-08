---
id: SPEC-0107
title: Verify sandbox payment before opening a priced learning pack
status: draft
goal: 4
data: identifying
---

A signed-in learner can use the configured ZarinPal sandbox to claim timed
access to a priced learning-pack edition. They can return to their private
purchases to check status and open a verified edition before its term ends.

## Acceptance criteria

- [ ] The server takes price, edition and term from the reviewed offer and sends
  the request only to the configured sandbox.
- [ ] A return or pending status alone grants no access. Verification binds to
  the server-held amount and authority.
- [ ] A current verified offer grants one term from verification. Retrying a
  verification returns the existing result. A changed, withdrawn, or expired
  offer with a verified payment is retained for manual review.
- [ ] The learner can see a generic receipt and open the purchased edition until
  its own expiry, even if a later edition is published.
- [ ] New checkouts require pre-launch sandbox mode. Earlier priced previews
  gain checkout eligibility on their next reviewed publication.

## Data

- **Stored:** The buyer relation, keyed offer index, payment lifecycle timestamps,
  and sealed edition, amount, access period and sandbox identifiers.
- **Encrypted:** The buyer's key seals the quote and gateway values with field and row binding.
- **Consent:** The learner explicitly starts a sandbox purchase after seeing the quoted terms.
- **Retention:** Operational purchase history survives the access term. Erasing
  the buyer deletes purchase data and identifiers.
- **Access:** The payer can read only their own orders and access periods.
- **Sent outside:** Sandbox merchant information, quoted amount, generic description,
  opaque callback and payment authority.
