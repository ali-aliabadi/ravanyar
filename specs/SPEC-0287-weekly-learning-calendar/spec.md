---
id: SPEC-0287
title: Download upcoming learning times from the weekly planner
status: draft
goal: 2
data: identifying
---

# Download upcoming learning times from the weekly planner

Supports capabilities 10 and 11. A client can download one calendar file for the
upcoming confirmed mentoring sessions, reserved workshops and workshop stages in
the week shown in their planner. The client chooses the reminder offset.

## Acceptance criteria

- Exports use the same active seats and confirmed times as the displayed week.
  Past events, cancelled seats, and unrelated appointments or client tasks are omitted.
- Times at a week boundary stay in the chosen Tehran week. Coincident learning
  starts become one reminder. The same time and account yield a stable opaque ID.
- Events have a generic summary and date only. Names, links, descriptions and
  event categories do not appear. Other accounts cannot export those times.
- The client chooses when to download and needs to import the file themselves.

## Data

- **Stored:** none. The file is generated from the existing private learning schedule.
- **Encrypted:** account data remains protected as before. The file holds only the
  scheduled dates chosen by the owner, a keyed opaque event ID and a generic label.
- **Access:** the authenticated client can export only their current schedule.
- **Consent:** the client explicitly downloads the file and controls any import.
- **Retention:** the server keeps no generated file. The owner controls downloaded copies.
- **Sent outside:** none by Ravanyar. A calendar import is the owner's own action.
