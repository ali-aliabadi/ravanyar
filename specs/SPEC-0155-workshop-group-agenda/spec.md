---
id: SPEC-0155
title: Share a timed group workshop agenda
status: draft
goal: 2
data: none
---

# Share a timed group workshop agenda

Sources: capability 9, Workshops, and capability 11, Smart Planner.

## Requirements

- A verified workshop organizer can arrange up to eight scheduled stages
  before the event starts. The stage labels come from a fixed educational
  list and each start is a number of minutes after the event starts.
- Stages have distinct start offsets and remain within the event's published
  time window. Editing a draft's schedule must preserve valid stage offsets.
- A registered attendee can read only the agenda for their own active
  workshop seat. Cancelling or withdrawing the workshop removes access.
- The agenda uses the workshop's current times, and shows no other attendee
  or private exercise information.

## Data

The only new data is a short list of educational stage codes and offset
minutes on the workshop. No identity, free text, clinical information or
additional sharing permission is stored.
