---
id: SPEC-0348
title: Let appointment participants test devices before the room opens
status: draft
goal: 1
data: clinical
---

# Let appointment participants test devices before the room opens

Clients and therapists can reach device setup from an upcoming appointment.
The entry control becomes available at the start of the existing call window.
This supports MVP capability 2.

## Acceptance criteria

- Both appointment lists link to preparation before the room opens. The browser shows the server's opening time in Tehran and updates Join when the window opens.
- The time lookup is restricted to the active participants of a booked appointment and returns only times. It does not create a room or issue a LiveKit token.
- Device checks use the existing local permission test and release the stream. Joining always needs an explicit click and the current server-side authorization.
- A closed room disables Join. Cancellation and rescheduling continue to block the old join operation. Existing re-entry and academic calls continue to work.

## Data

- **Stored:** Nothing new. The endpoint reads existing appointment times.
- **Encrypted:** No changes. Device test media remains in the browser until its tracks stop.
- **Consent:** The browser asks for permission only after a device test click. The test grants no recording or AI consent.
- **Retention:** No stored access check or device result. Timing and local results are discarded on leaving the view.
- **Access:** The time response is scoped to the booked participants and non-cacheable.
- **Sent outside:** Nothing during device setup. The existing LiveKit connection starts on an explicit join.
