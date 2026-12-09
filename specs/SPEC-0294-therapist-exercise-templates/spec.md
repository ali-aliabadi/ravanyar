---
id: SPEC-0294
title: Draft a therapist exercise from a template
status: draft
goal: 2
data: none
---

# Draft a therapist exercise from a template

Supports the therapist-approved exercise templates in MVP capability 11.
An approved therapist can start from a preset instruction about reviewing a
resource, reviewing an agreed exercise or preparing for the next session.

## Acceptance criteria

- Applying the selected template fills only an empty instruction field.
  The therapist can edit the text and choose the source, date and cadence independently.
- A draft keeps its ordinary submit step and always belongs to the selected finished session.
  Switching sessions resets the template selection along with the rest of the form.
- The client receives the therapist's submitted instruction in the ordinary private exercise list.

## Data

Template selection is local to the open form and never persisted. An explicit
assignment uses the existing encrypted exercise payload and access controls.
