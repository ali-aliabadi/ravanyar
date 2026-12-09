---
id: SPEC-0297
title: Browse private journal entries by recent date window
status: draft
goal: 2
data: clinical
---

# Browse private journal entries by recent date window

Supports reviewing diary history in MVP capability 16. Clients can browse their
own entries within the last 7, 28 or 90 Tehran calendar days.

## Acceptance criteria

- The date window combines with the existing category filter before pagination.
  All dates remain the default and today's Tehran date is included.
- A recurring-category link opens the same 28 dates counted in that panel.
- The list continues to return only entry metadata to its owner. Sharing is
  independent of filters and requires the existing separate action.

## Data

- **Stored:** No new data. Date windows use existing entry timestamps.
- **Encrypted:** Existing note, audio and category encryption stays in place.
- **Consent:** The owner selects their own filters and consents separately to any sharing.
- **Retention:** Existing individual and account deletion lifecycle applies.
- **Access:** The owner-only query and private audit entry are used.
- **Sent outside:** Nothing.
