---
id: SPEC-0144
title: Planner templates for personal study
status: draft
goal: 2
data: none
---

# Planner templates for personal study

Source: capability 11, Smart Planner.

## Requirements

- The new personal task editor offers templates for reading a chapter,
  preparing questions for a meeting, and reviewing study notes.
- The client explicitly fills the existing draft form from a template. A
  template may suggest a title and repetition. The client can change the
  title, priority, cadence, count, and date before saving.
- The client chooses the first due date for a recurring template using the
  planner's existing supported dates.
- Editing an existing task does not offer templates. Selecting or applying
  a template does not create a task or a reminder.

## Data

No new data is collected. The usual encrypted task payload is saved only
when the client submits the existing personal task form. The selected
template is never sent or persisted. The templates are study aids.
