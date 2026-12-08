---
id: SPEC-0160
title: Export upcoming workshop stages to a private calendar
status: draft
goal: 2
data: none
---

# Export upcoming workshop stages to a private calendar

Source: capability 11, Smart Planner.

## Requirements

- A registered attendee can download a calendar file for the remaining
  stages of that workshop and choose the calendar reminder lead time.
- The file uses a generic private event title, actual stage start times,
  and opaque event IDs stable across repeat downloads of those times.
- Cancelled, withdrawn and expired seats cannot download a schedule.
  The export contains no workshop title, topic label or names.
- The usual whole-workshop calendar remains available.

## Data

No new data is stored. The authenticated client requests a local download.
A new reminder preference is not persisted or sent to a calendar provider.
