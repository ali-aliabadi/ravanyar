---
id: SPEC-0162
title: Print a private adult staff learning record
status: draft
goal: 5
data: identifying
---

# Print a private adult staff learning record

Source: capability 20, Child-Safe Program.

## Requirements

- After completing all current learning checks in the adult staff guide,
  the learner can open a private printable completion record.
- The record states the course, completed modules and their editions,
  and the actual completion date. It documents the completed Ravanyar
  learning checks and draws no conclusion about the centre's accreditation.
- Clearing a completion or moving to a new edition removes eligibility
  until the learner completes the current checks.
- Only the learner can open the record. Printing is a separate local
  browser action, with no public registry or employer lookup.

## Data

- **Stored:** no new persistent record. The page is generated from existing
  encrypted learning-check completions.
- **Encrypted:** the account-bound completion field remains sealed and the
  print route reads it through the owning account.
- **Access:** the active learner can see the current-edition record.
- **Consent:** the learner opens and separately chooses to print or save the
  record. There is no third-party delivery.
- **Retention:** no server copy of the printable view is created. Learning
  completions retain their existing deletion and account-erasure behavior.
- **Sent outside:** none by Ravanyar.
