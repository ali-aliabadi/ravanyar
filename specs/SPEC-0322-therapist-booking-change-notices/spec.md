---
id: SPEC-0322
title: Show recent appointment changes on the therapist schedule
status: draft
goal: 1
data: identifying
---

# Show recent appointment changes on the therapist schedule

Approved therapists can see cancelled and rescheduled bookings on their own
schedule. This serves change notices in MVP capability 2.

## Acceptance criteria

- The schedule shows recent cancellations and moves from the previous seven
  days, with the original appointment time and the time of the change.
- A replacement appointment stays in the normal booked schedule. The change
  notice reports the original appointment only.
- Notices show neither the client's identity nor details from their record.

## Data

- **Stored:** No new data. Existing booking times and status are reused.
- **Encrypted:** Client names and other identifying or clinical content are never read by this view.
- **Consent:** The therapist opens their own schedule.
- **Retention:** The view covers the previous seven days and keeps no separate notice store.
- **Access:** The active approved therapist who owned the appointment.
- **Sent outside:** Nothing.
