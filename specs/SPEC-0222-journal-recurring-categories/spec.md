---
id: SPEC-0222
title: Review recurring journal categories privately
status: draft
goal: 2
data: clinical
---

# Review recurring journal categories privately

Supports MVP capability 16. The client can see which of their own selected
categories appear across multiple weeks and open that category's entries.

## Acceptance criteria

- The trends panel shows categories present in at least two of the existing
  four weekly windows, with the number of weeks and notes.
- Each recurring category opens the matching journal filter. Detailed weekly
  counts remain available.
- Unlabeled notes and a category present in just one week stay out of the
  recurrence summary.
- Counts are derived solely from the owner's existing explicit categories,
  without inspecting note text or sharing data.

## Data

- **Stored:** Nothing new. Use the existing private category counts.
- **Encrypted:** Existing note content and category blind indexes stay as
  stored today.
- **Access:** Only the journal owner receives the existing activity response.
- **Consent:** Opening the trends panel and using the category are explicit.
- **Sent outside:** Nothing.
- **Retention:** Closing or leaving the view clears the displayed summary.
