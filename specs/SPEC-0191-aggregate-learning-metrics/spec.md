---
id: SPEC-0191
title: Report privacy-preserving learning-pack activity totals
status: draft
goal: 4
data: identifying
---

# Report privacy-preserving learning-pack activity totals

Extends the shared product measurement requirement to sandbox learning-pack
checkout and private, self-reported lesson completion.

## Acceptance criteria

- The administrator sees checkout attempts started in the previous complete
  Gregorian month in Tehran, plus the share granted and the share of granted
  purchases marked complete by the end of that month.
- Display the total only when at least five distinct clients contributed. Display
  either rate only when at least five distinct clients contributed to each side.
- Both the appointment and learning figures use the existing admin metrics screen.
  The learning figures are identified as sandbox activity and aggregate progress.

## Data

- **Stored:** No new records. The database derives the figures from existing
  purchase state, opaque account IDs, and completion timestamps.
- **Encrypted:** The query does not retrieve quotes, authorities, payment references,
  lesson text or the identity fields of any account.
- **Access:** Authenticated administrators receive platform-wide figures only.
  The report applies the existing small-cohort disclosure threshold.
- **Consent:** The underlying completion marks are optional and remain clearable.
  Operators receive thresholded totals and rates.
- **Retention:** The report is computed on demand. It does not create another copy.
- **Sent outside:** Nothing.
