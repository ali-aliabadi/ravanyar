---
id: SPEC-0317
title: Report a scheduling problem after an appointment changes
status: draft
goal: 1
data: identifying
---

# Report a scheduling problem after an appointment changes

A client can report an issue from their history after an appointment is
cancelled or rescheduled. This serves scheduling and support in MVP capability 2.

## Acceptance criteria

- Clients can record a private scheduling report on their own changed booking
  within 30 days of the cancellation or reschedule time.
- The changed booking accepts only the scheduling category. Existing saved
  reports can still be read or withdrawn under their current scope.
- An internal reviewer sees the category and share time only after the client
  separately chooses to disclose it. Booking, attendance and payment stay independent.

## Data

- **Stored:** The existing encrypted scheduling category and support timestamps.
- **Encrypted:** The category remains encrypted with the reporter's key and its existing row binding.
- **Consent:** The separate existing review action authorizes internal disclosure.
- **Retention:** Reports keep the existing withdrawal and account erasure behavior.
- **Access:** The reporting client and the explicitly authorized internal review queue.
- **Sent outside:** Nothing.
