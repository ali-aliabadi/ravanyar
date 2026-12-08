---
id: SPEC-0109
title: Show an invitation-only workplace education schedule
status: draft
goal: 5
data: none
---

Admins can schedule educational activities for a workplace program. Invited
clients can see its upcoming titles and Tehran times after opening the existing
invitation.

## Acceptance criteria

- [ ] An admin can add or remove a scheduled activity on an active program.
- [ ] The invite returns upcoming and in-progress activities in order of start.
- [ ] Retiring the invite ends access to its schedule.
- [ ] Earlier programs continue to open with an empty schedule.

## Data

The schedule contains only activity titles and times. It follows the existing
invitation boundary. The app records no employee access history or attendance.
