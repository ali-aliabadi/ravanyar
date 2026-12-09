---
id: SPEC-0311
title: Filter private clinical access history by date
status: draft
goal: 1
data: clinical
---

# Filter private clinical access history by date

The owner can narrow the clinical access audit to recent Tehran dates. This
supports access review in MVP capability 3.

## Acceptance criteria

- The history offers the last 7, 30 or 90 Tehran calendar days including today.
- A date window works on its own or together with a clinical access purpose.
- Filters apply before pagination and reset when the owner closes the history.

## Data

- **Stored:** No new records or preferences. The filter reads the existing audit timestamps.
- **Encrypted:** No clinical contents are read or returned. The existing audit and therapist labels are unchanged.
- **Consent:** Viewing the history remains available only to the account that owns it.
- **Retention:** The filter lives only in the open view and in the request body.
- **Access:** The signed-in client sees only their successful therapist-access entries.
- **Sent outside:** Nothing.
