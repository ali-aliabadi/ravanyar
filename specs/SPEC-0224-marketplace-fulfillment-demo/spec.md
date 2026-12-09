---
id: SPEC-0224
title: Demonstrate marketplace fulfillment with a synthetic order
status: draft
goal: 4
data: identifying
---

# Demonstrate marketplace fulfillment with a synthetic order

Supports capability 6. An allowlisted test account can create a synthetic
order against a current draft when the pre-launch site has no payment
gateway configured. The receipt can progress through the existing test
delivery queue.

## Acceptance criteria

- The demo action is limited to allowlisted test accounts in pre-launch,
  with no configured marketplace checkout. The buyer sees the amount and
  explicitly confirms.
- A synthetic order is marked separately and has no gateway authority,
  reference, charge, address or real shipment. Repeating the same action
  returns the same receipt.
- Only the owner can create and read their test order. Staff can mark its
  progress through the existing test delivery queue.
- Paid, stale or unauthorized drafts are rejected. The existing sandbox
  and live payment routes keep their verified-payment rules.

## Data

- **Stored:** A synthetic receipt flag and timestamps on an existing
  test account's order.
- **Encrypted:** The cart snapshot stays encrypted with the owner's key.
- **Access:** Only the test buyer can open the order and receipt. Staff see
  test delivery IDs and dates through the existing queue.
- **Consent:** The buyer explicitly confirms the shown test amount.
- **Sent outside:** Nothing. This flow does not call a payment or delivery provider.
- **Retention:** Existing draft and account deletion behavior applies.
