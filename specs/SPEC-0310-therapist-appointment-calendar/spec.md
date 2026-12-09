---
id: SPEC-0310
title: Download a private appointment preparation reminder
status: draft
goal: 1
data: identifying
---

# Download a private appointment preparation reminder

An approved therapist can download a calendar reminder for an upcoming booked
appointment from their own schedule. This serves appointment preparation in MVP
capability 1 and calendar reminders in capability 11.

## Acceptance criteria

- The owning therapist can download a calendar event with a reminder fifteen
  minutes before the appointment. The same booking produces the same calendar ID.
- Future confirmed bookings appear with the download control. An unrelated
  therapist or a client cannot use the download endpoint. Cancelled, moved and
  started bookings are rejected.
- The private event contains only a generic label, the times, and an opaque ID.
  The download explains that subsequent booking changes must be made in the
  calendar separately.

## Data

- **Stored:** Nothing new. The event uses the existing appointment times.
- **Encrypted:** The file contains neither clinical text nor personally identifying labels. The event ID is derived using a keyed hash.
- **Consent:** The therapist chooses to download the file and import it separately.
- **Retention:** The therapist controls their own copy. The existing booking audit retention applies.
- **Access:** The approved therapist for the active booking only.
- **Sent outside:** Nothing by the app. A therapist may import the file of their own accord.
