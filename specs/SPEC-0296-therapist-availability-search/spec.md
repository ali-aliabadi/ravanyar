---
id: SPEC-0296
title: Filter therapist search by upcoming availability
status: draft
goal: 1
data: none
---

# Filter therapist search by upcoming availability

Supports MVP capability 2 and the search-to-profile step in the new-client
journey. The directory can show only therapists with a bookable time in the
next seven days.

## Acceptance criteria

- The optional filter combines with name and specialty before pagination.
  Clearing the filters restores the full directory and ordinary profile links.
- Availability uses the booking rules for lead time, withdrawals, bookings,
  payment holds and approved profiles.
- The search response contains the existing public profile fields. The filter
  does not save a search or disclose anyone's booking or payment information.

## Data

No new data is stored. The search request carries the filter with existing form
fields and the response lists only public profiles.
