---
id: SPEC-0293
title: Assign weekly exercises after a session
status: draft
goal: 2
data: clinical
---

# Assign weekly exercises after a session

MVP capability 11 lets the therapist schedule the same between-session exercise
on the same weekday for several weeks after a finished booking.

## Acceptance criteria

- A therapist chooses once, daily or weekly in the existing assignment form.
  Repeating requires the first Tehran due date and the number of occurrences.
- Weekly dates are seven days apart and fit within the existing 60-day horizon.
  Incompatible repeat counts and out-of-range series produce no exercises.
- Each occurrence can be completed separately in the existing exercises and
  planner views. Existing one-time and daily requests keep the same behavior.

## Data

- **Stored:** One existing exercise record per occurrence under the finished booking.
- **Encrypted:** The text, resource reference, date and completion state use the client's key and the individual row location.
- **Consent:** The treating therapist deliberately chooses the cadence and count within the existing care relationship.
- **Retention:** The existing exercise and account deletion lifecycle applies.
- **Access:** The booked client and approved therapist use the existing audited access.
- **Sent outside:** Nothing.
