---
id: SPEC-0141
title: Coordinate a timed workshop breakout exercise
status: draft
goal: 4
data: none
---

A verified organizer can start and end an exercise round during a published
workshop. Assigned participants see the same end time as the organizer.

## Acceptance criteria

- [ ] Only the current organizer can start or stop a round during their
  published workshop with groups enabled.
- [ ] The duration is selected from short presets and ends no later than the
  scheduled workshop. A retry does not extend the active round.
- [ ] Only registered attendees with assigned groups can read the active time.
  Once the timer expires, the exercise is no longer shown as active.
- [ ] Nothing reveals which other people are in a group.

## Data

One optional round end time on the workshop. No participant details or
communications are added.
