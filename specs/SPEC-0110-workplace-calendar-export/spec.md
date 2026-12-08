---
id: SPEC-0110
title: Export a discreet workplace program calendar
status: draft
goal: 5
data: none
---

An invited learner can download upcoming activities into their own calendar.
The reminders use a generic title and show the original activity times.

## Acceptance criteria

- [ ] Only a signed-in client with a current invitation can export the schedule.
- [ ] The file contains future scheduled activities and a generic reminder thirty
  minutes before each activity.
- [ ] Repeated exports use the same private identifiers for the same client and
  events. The file includes no activity titles, employer names or invitation code.
- [ ] The download and calendar import remain at the client's discretion.

## Data

The export returns activity times and private, stable calendar identifiers.
It adds no stored data or employer-visible activity.
