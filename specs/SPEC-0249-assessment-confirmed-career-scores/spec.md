---
id: SPEC-0249
title: Record confirmed career-interest scores in assessment reports
status: draft
goal: 3
data: clinical
---

A treating clinician can confirm the six paper-form career-interest
scores within an existing completed appointment. The client can see
those scores beside the clinician's plain-language summary.

## Acceptance criteria

- [ ] Save all six integer scores in the official paper version's zero
  to ten range. Accept them only for that named instrument and edition.
- [ ] The completed appointment's current approved clinician can set,
  replace or clear the scores. An edit from an older client preserves
  them when the instrument and edition are unchanged.
- [ ] The owning client sees the six confirmed scores. The professional
  interpretation remains scoped to the treating clinician.
- [ ] Calculation in the browser still keeps all entries local.

## Data

- **Stored:** Six optional career-interest totals are stored with the existing confirmed assessment payload. No item answers are stored.
- **Encrypted:** The existing client data key and row-specific associated data seal the expanded payload.
- **Consent:** The treating clinician explicitly saves the client-visible report as part of the existing session workflow.
- **Retention:** Clearing the scores or deleting the report removes them. Account erasure shreds the key and removes the result.
- **Access:** The current approved therapist for the completed appointment and the owning client through existing audited reads.
- **Sent outside:** None.
