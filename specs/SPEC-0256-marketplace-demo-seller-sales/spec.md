---
id: SPEC-0256
title: Report simulated order activity by marketplace seller
status: draft
goal: 4
data: identifying
---

The pre-launch Marketplace administration list shows the number of
active simulated orders containing each seller's items and their
quoted subtotal. Attribution is captured when the test order is made.

## Acceptance criteria

- [ ] A simulated order contributes once per seller, with the seller's
  item subtotal. Items without a seller do not contribute.
- [ ] Cancellation reverses the original contribution exactly once,
  even if the product is later linked to a different seller.
- [ ] Reports are available only in administrator staging views and
  expose aggregate counts and values.
- [ ] Older synthetic orders and real gateway payments do not
  contribute to this report.

## Data

- **Stored:** Per-seller aggregate test totals. Each newly issued test receipt stores its attribution in ciphertext for cancellation.
- **Encrypted:** The buyer's existing data key seals the receipt attribution with the receipt ID and field as associated data.
- **Consent:** The allowlisted staging buyer deliberately confirms the simulated order or cancellation.
- **Retention:** The receipt attribution follows the existing order and account deletion rules. Anonymous synthetic aggregate totals are retained.
- **Access:** The account-owned action can read attribution for cancellation. The administrator sees seller-wide totals.
- **Sent outside:** None.
