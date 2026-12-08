---
id: SPEC-0156
title: Show registered workshop stages in the weekly planner
status: draft
goal: 2
data: none
---

# Show registered workshop stages in the weekly planner

Source: capability 11, Smart Planner.

## Requirements

- The client's weekly calendar shows the start and fixed educational label
  of each current workshop agenda stage in that week.
- The agenda includes stages whose times fall in the week even when the
  workshop starts in the previous one.
- Cancelling a seat or withdrawing the workshop removes its stages from the
  calendar. The response omits other participants, workshop names, and any
  private joining instructions.
- The stage links back to the client's existing workshop registrations.

## Data

No new data is stored. The stage list uses the existing active registration
scope and returns fixed stage labels and times to that same authenticated
client. The private calendar response stays uncached.
