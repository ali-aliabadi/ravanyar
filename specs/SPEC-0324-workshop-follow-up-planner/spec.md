---
id: SPEC-0324
title: Draft a private planner task from a workshop follow-up
status: draft
goal: 2
data: identifying
---

# Draft a private planner task from a workshop follow-up

An eligible workshop attendee can turn a follow-up into a separate private
planner task. This serves group-to-personal planning in MVP capability 11.

## Acceptance criteria

- The workshop follow-up can open an editable personal task draft.
- A valid shared due date is suggested when it fits the private planner's time
  window. The title is generic and can be edited before saving.
- A task is created only after the attendee saves. Workshop identifiers and
  handout text are not copied into the task.
- The existing workshop completion stays independent of the personal task.

## Data

- **Stored:** A normal private planner task after deliberate submission.
- **Encrypted:** The existing planner payload keeps the title and due date encrypted.
- **Consent:** Access to the handout precedes the draft, and the attendee chooses to save.
- **Retention:** Unsubmitted drafts are temporary. Saved tasks use existing planner retention and removal.
- **Access:** Only the task owner can read or change the planner task.
- **Sent outside:** Nothing.
