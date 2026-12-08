---
id: SPEC-0170
title: Show a coarse training priority for closed workplace surveys
status: draft
goal: 5
data: identifying
---

# Show a coarse training priority for closed workplace surveys

Supports capability 12. An internal programme editor can use a closed survey
to choose a future education topic.

## Acceptance criteria

- The result is available only to an administrator after the invite is retired.
- Every available response option must have at least five participants.
- A qualifying result shows only the leading topic or that the lead is tied.
  It includes no counts, percent values, breakdowns, receipts, or export.
- Programmes without a survey have no result. Participants and employers have
  no direct report access.

## Data

- **Stored:** No new fields. Reads the existing sealed programme tally.
- **Encrypted:** The aggregate remains encrypted under the programme's wrapped key.
- **Access:** Administrator only, after the survey is closed. Below the threshold
  the report returns the same suppression marker regardless of which groups are small.
- **Consent:** Uses the existing optional, explicitly confirmed training topic vote.
- **Retention:** No new copy of the tally or report is persisted.
- **Sent outside:** Nothing.
