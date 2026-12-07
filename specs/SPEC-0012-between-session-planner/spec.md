---
id: SPEC-0012
title: Assign and track a between-session exercise
status: draft
goal: 2
data: clinical
---

## Problem

There is no actionable task when a therapist and client agree to an exercise during a session.

## Outcome

A therapist selects a recent finished appointment and writes an exercise. The client sees that
exercise in a private planner and can mark it done or reopen it. The therapist can see progress
on exercises they assigned for that appointment.

## Scope

Manual text exercises for booked sessions whose scheduled 50 minutes have passed. The therapist
picker shows the 30 most recent eligible sessions. Exercise reminders, due dates, group plans,
automation, task editing and clinical summaries are separate work.

## Acceptance criteria

- [ ] An authorized therapist assigns an exercise from an eligible session. Another therapist,
  a client attempting assignment, an upcoming booking and a cancelled session are rejected.
- [ ] The assigned client can read the exercise, mark it complete, and reopen it. A different
  client cannot discover or update it. The assigning therapist sees completion on readback.
- [ ] The text and completion state are encrypted and reads are logged. Responses carrying them
  are non-cacheable. Account deletion removes exercises from both parties' views.

## Data

- **Stored:** Opaque exercise ID, booking FK, creation time, encrypted exercise text and completion state.
- **Encrypted:** The complete payload under the client's key with row-specific associated data. No blind index.
- **Consent:** The assigned exercise is part of the existing booked care relationship. The therapist explicitly sends it to the client and the client chooses whether to record completion. No sharing outside the pair.
- **Retention:** While both accounts exist. Deleting either account removes associated exercises. Deleting the client also shreds their key.
- **Access:** The booked client can read and change completion. The assigning therapist can read exercises only on their own sessions. Every payload read is access-logged.
- **Sent outside:** Nothing. Exercises stay within Ravanyar.
