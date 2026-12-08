---
id: SPEC-0023
title: Set deadlines for between-session exercises
status: draft
goal: 2
data: clinical
---

An approved therapist can set an optional due day for an exercise while assigning it. The
client and therapist can see the due day in the planner. An unfinished exercise becomes
overdue on the day after its deadline in Tehran.

## Acceptance criteria

- [ ] A therapist can set a due day from today through 60 days ahead using a Jalali date label.
- [ ] The API rejects dates in the past or beyond the supported range in Tehran time.
- [ ] An exercise without a deadline keeps its existing behavior. Completion and reopening
  retain the deadline. The overdue indicator appears only while the exercise is unfinished.
- [ ] The existing relationship and role checks apply to the due day along with the exercise.

## Data

- **Stored:** An optional ISO date inside the existing exercise payload.
- **Encrypted:** The due day uses the client's exercise key and row binding. The computed
  overdue indicator is not retained separately.
- **Consent:** This is the existing exercise assignment workflow.
- **Retention:** Deleting either side of the exercise removes the deadline.
- **Access:** The client and approved therapist on the appointment. Existing exercise reads
  already write an audit entry.
- **Sent outside:** No calendar service, notification provider, or other third party receives it.
