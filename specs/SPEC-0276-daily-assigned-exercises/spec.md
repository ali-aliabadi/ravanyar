---
id: SPEC-0276
title: Assign a daily exercise for several dates after a session
status: draft
goal: 2
data: clinical
---

# Assign a daily exercise for several dates after a session

Supports MVP capability 11. An approved therapist can repeat a finished session's exercise
across consecutive Tehran dates. The client can complete each occurrence separately.

## Acceptance criteria

- The ordinary one-time exercise remains the default. Repeating requires a first due date,
  an explicit number of occurrences and all dates inside the existing planning horizon.
- The assignment is atomic. Every occurrence uses a distinct ID and its own encrypted
  text, due date and completion state. The response continues to identify the first exercise.
- The existing finished-session, approved-therapist and client boundaries apply. The
  same attached resource is available to the client under existing publication rules.

## Data

- **Stored:** Existing encrypted exercise records, one per due date, under the same booking.
- **Encrypted:** Exercise content, date and state use the client's key and each row location.
- **Consent:** The treating therapist deliberately assigns the occurrences. The completed
  booking and ordinary between-session consent boundaries apply.
- **Retention:** The normal exercise and account-erasure lifecycle applies.
- **Access:** The booked client and approved assigning therapist use the existing audited reads.
- **Sent outside:** Nothing.
