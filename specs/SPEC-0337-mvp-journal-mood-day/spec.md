---
id: SPEC-0337
title: Open private journal entries for a mood check-in day
status: draft
goal: 2
data: clinical
---

# Open private journal entries for a mood check-in day

Clients can deliberately open the notes logged on the same local day as a
mood check-in. This supports private self-review in MVP capability 16.

## Acceptance criteria

- A client can select a check-in day to view only entries created on that Tehran calendar date.
- The selected day combines with the private category filter and uses the same list pagination and entry controls.
- The date selection is temporary. No note or check-in is modified, linked in storage or automatically shared.

## Data

- **Stored:** Nothing new. The list filters on existing journal timestamps.
- **Encrypted:** Note content and categories use their existing encryption. A date-filtered list returns the existing minimal record metadata.
- **Consent:** The client explicitly chooses a day. Sharing still uses its own controls.
- **Retention:** No saved link or filter. The exact date is sent in the request body.
- **Access:** The authenticated client only sees entries from their own journal. The existing read audit applies.
- **Sent outside:** Nothing.
