---
id: SPEC-0190
title: Let buyers mark a purchased lesson complete
status: draft
goal: 4
data: identifying
---

# Let buyers mark a purchased lesson complete

Supports capabilities 8 and 21. The owner of a purchased edition can record
their progress and see the completion mark on the purchase receipt.

## Acceptance criteria

- Only the buyer with active access can mark a purchased lesson complete.
- A repeated request preserves the first completion time. The same buyer can
  clear the mark, including after the lesson's access window has ended.
- The private receipt retains the mark when access expires. The lesson
  continues to follow the existing entitlement check.

## Data

- **Stored:** One optional self-reported completion timestamp per purchase.
- **Encrypted:** Other purchase details retain their existing encryption. The
  timestamp is linked only to the purchase's opaque identifier.
- **Access:** The authenticated buyer. The mark is private and does not issue a credential.
- **Consent:** The buyer deliberately sets and can clear the completion mark.
- **Retention:** Completion follows purchase retention and account erasure.
- **Sent outside:** Nothing.
