---
id: SPEC-0060
title: Record therapist-confirmed assessment results in the client record
status: draft
goal: 1
data: clinical
---

The therapist on a completed appointment can publish an assessment result to the client's
record. The entry captures the instrument name, assessment date and a clinician-written
result. This increment supports one editable result per appointment.

## Acceptance criteria

- [ ] A verified therapist can publish, correct or remove the result on their completed appointment.
- [ ] Before saving, the therapist sees that the result will be shown to the client.
- [ ] The client can read their results. Another therapist, administrator or client cannot read them.
- [ ] All result fields are encrypted and reads use the existing clinical access audit.
- [ ] Only therapist-entered results are stored. There is no questionnaire or automated interpretation.

## Data

- **Stored:** Booking UUID, opaque result UUID, timestamps and encrypted assessment name, date and result.
- **Encrypted:** Assessment text and date are sealed under the client's data key with the row UUID as associated data.
- **Consent:** The therapist explicitly publishes to the client's own record. There is no external sharing.
- **Retention:** Until the author removes the result or either appointment participant erases their account.
- **Access:** The client and that approved booking therapist. Authorized reads record opaque actor and subject IDs.
- **Sent outside:** Nothing.
