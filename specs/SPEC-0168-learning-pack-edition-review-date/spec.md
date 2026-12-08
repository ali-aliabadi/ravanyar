---
id: SPEC-0168
title: Show verified review dates for published learning editions
status: draft
goal: 4
data: identifying
---

# Show verified review dates for published learning editions

Supports capability 21. The catalogue can show the human review date that applies
to the published edition of each pack.

## Acceptance criteria

- A reviewer approving a draft records the approval time for its current revision.
  Repeating an unchanged approval preserves the original time.
- Publication copies the approval date into the edition snapshot and can show it on
  the public card. A withdrawn or revised draft needs a new approval to carry a date.
- The editorial history shows each edition's date without including a reviewer name,
  identifier or verdict details. Existing approvals without timestamp remain undated.

## Data

- **Stored:** A UTC approval timestamp on the current reviewed draft and immutable
  edition snapshot. Existing reviewer IDs remain internal to draft assignments.
- **Encrypted:** The date is editorial metadata. No identifying text or clinical data
  is added to the draft or edition.
- **Access:** The public can see the date for the current published edition.
  Administrators can see published edition dates. The source review assignment remains
  restricted to the editor and assigned reviewer.
- **Consent:** The reviewer deliberately confirms approval for the current revision.
- **Retention:** Changing a draft clears its date. The published snapshot retains the
  editorial date with no reviewer association on the edition.
- **Sent outside:** No automated notification or external request.
