---
id: SPEC-0127
title: Let participants file a technical appointment report
status: draft
goal: 1
data: identifying
---

Either participant can request review of a technical problem with a booked
appointment. The form records a fixed problem category and a submission time.

## Acceptance criteria

- [ ] Only the appointment's participants can submit their own report, starting
  when the call opens and for 30 days after the start. The same participant
  can read or withdraw it even after the submission window closes.
- [ ] Submitting again updates the same report. Invalid categories are rejected.
- [ ] The form has no free text or attachments. Filing is voluntary.
- [ ] The reporter sees when the report was saved and can withdraw it.

## Data

- **Stored:** Opaque appointment and reporter references, timestamp and a fixed
  technical category. No clinical contents or contact details are collected.
- **Encrypted:** The category is sealed under the reporter's key and row binding.
- **Consent:** The reporter deliberately selects a category and submits.
- **Retention:** Withdrawal and either participant's account erasure remove the report.
- **Access:** Only the reporter can read the report. Reads use a report audit purpose.
- **Sent outside:** Nothing.
