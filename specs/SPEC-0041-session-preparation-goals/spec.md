---
id: SPEC-0041
title: Show follow-up goals when a therapist prepares for a session
status: draft
goal: 1
data: clinical
---

From an upcoming booked slot, the therapist can review the goals they recorded with that
client in earlier sessions. This view helps the therapist prepare and is read-only.

## Acceptance criteria

- [ ] The therapist can open their existing goals from the selected upcoming booking.
- [ ] A cancelled, moved or unrelated booking gives no access to preparation data.
- [ ] The therapist cannot create a new goal for an unfinished appointment.
- [ ] Opening the goals records an access decision and sends no outside notification.

## Data

- **Stored:** No new persistent fields. The view uses existing bookings and goals.
- **Encrypted:** Goal text and state remain sealed under the client’s key.
- **Consent:** The view uses the existing clinical relationship between the booked therapist and the client. No third party gets access.
- **Retention:** Existing goal and booking retention applies.
- **Access:** Only the approved therapist for the selected booking, and only goals they authored for that client. Reads are audited.
- **Sent outside:** Nothing leaves Ravanyar.
