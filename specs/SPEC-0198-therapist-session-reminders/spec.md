---
id: SPEC-0198
title: Remind therapists about booked sessions and preparation
status: draft
goal: 1
data: identifying
---

# Remind therapists about booked sessions and preparation

Supports capabilities 1 and 2. Show the next session inside the signed-in
therapist app and link to preparation before the session starts.

## Acceptance criteria

- An approved therapist sees the next active booking on their own schedule
  within the existing 24-hour reminder window.
- Before the start time the therapist can open the existing preparation screen.
  The join link opens at the normal call time and uses the therapist route.
- The reminder stays inside the app and shows the appointment time and actions.
  Cancellation, sign-out, lost approval and entering a call clear the banner.
- Client reminders keep their current window and navigation.

## Data

- **Stored:** No new fields. The browser holds an opaque booking ID and times.
- **Encrypted:** Existing appointment protection and TLS apply.
- **Access:** The approved therapist assigned to the booked appointment.
  The preparation screen separately authorizes any clinical reads.
- **Consent:** Appointment consent covers the authenticated schedule view.
- **Retention:** The reminder expires when the call window closes.
- **Sent outside:** Nothing.
