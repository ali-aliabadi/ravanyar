---
id: SPEC-0235
title: Keep a professional interpretation alongside the client assessment report
status: draft
goal: 3
data: clinical
---

The treating therapist can record source scores and a professional
interpretation alongside the plain-language result seen by the client.

## Acceptance criteria

- [ ] The client continues to receive the confirmed plain-language report.
- [ ] The approved treating therapist can add, edit and clear the optional
  technical report from their existing assessment screen.
- [ ] Older clients editing the plain-language result preserve the report.
- [ ] The technical report is encrypted and removed with the assessment.
- [ ] The system never calculates a score or interprets results on behalf of the therapist.

## Data

- **Stored:** Optional source scores and interpretation in the existing encrypted assessment payload.
- **Encrypted:** The client's current assessment key and row-specific associated data protect both reports.
- **Access:** The existing audited assessment editor for the approved treating therapist. The client-facing timeline and result APIs return the confirmed plain-language report.
- **Consent:** Existing care and record consent applies to the clinician's confirmed documentation. No new sharing is introduced.
- **Sent outside:** None.
- **Retention:** The technical report is cleared on request within the editor or removed with the assessment or the account.
