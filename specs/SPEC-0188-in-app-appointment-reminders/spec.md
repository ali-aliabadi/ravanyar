---
id: SPEC-0188
title: Remind signed-in clients about the next appointment in the app
status: draft
goal: 1
data: identifying
---

# Remind signed-in clients about the next appointment in the app

Supports capability 2 and the session-day reminder in attachment 1. Show the
next booked appointment during the 24 hours before its scheduled start, and
provide a direct join link when its normal call window opens.

## Acceptance criteria

- The client can see the appointment reminder while using the signed-in app.
  The message contains its time and uses the existing call window.
- Upcoming reminders become visible and the link becomes available at the
  relevant times while the app is open. Refocusing checks the current booking.
- Cancelled and withdrawn appointments do not show a join link. The banner
  clears at sign-out, on the consent screen and while a live room is open.

## Data

- **Stored:** No new fields. The browser keeps the opaque booking ID and times in memory.
- **Encrypted:** Existing appointment protections and TLS apply.
- **Access:** Only the owner of the booked appointment.
- **Consent:** The banner appears within the authenticated app. SMS reminders
  continue to require their separate permission.
- **Retention:** The reminder clears when the call window ends and is not persisted.
- **Sent outside:** Nothing. The feature runs inside the signed-in app.
