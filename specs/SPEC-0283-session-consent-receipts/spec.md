---
id: SPEC-0283
title: Show private receipts for session summary consent
status: draft
goal: 1
data: identifying
---

# Show private receipts for session summary consent

Supports capabilities 1 and 23. A client can review their own summary consent from
a booking. A therapist can review their own consent from a reserved time or note
list entry. The receipt shows the exact disclosure version and the grant and
withdrawal dates, including after the appointment ends.

## Acceptance criteria

- Each participant can read only their own consent rows for that booking, newest
  first. A different account cannot use the booking ID to inspect them.
- The receipt remains available after withdrawal, cancellation or closure while
  the existing booking and receipt are retained. An empty receipt shows that the
  account has no recorded grant.
- Opening the receipt is read-only and does not request a call token or access to
  media. Consent and assistant eligibility continue to use their existing rules.

## Data

- **Stored:** no new data. The source is the existing per-booking consent ledger.
- **Encrypted:** the receipt reads only the existing version and timestamps. It
  contains no names, media, transcripts or clinical content.
- **Access:** the authenticated booked participant reads that account's grants and
  withdrawals. Responses are not cacheable.
- **Consent:** the existing per-use grant and withdrawal continue to apply.
- **Retention:** deleting either account follows the existing consent erasure policy.
- **Sent outside:** none.
