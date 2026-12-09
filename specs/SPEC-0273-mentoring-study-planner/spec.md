---
id: SPEC-0273
title: Let a learner plan a mentoring follow-up in their private planner
status: draft
goal: 2
data: clinical
---

# Let a learner plan a mentoring follow-up in their private planner

Supports MVP capability 11 and capability 24. A learner who has received an educational
reference can open the planner with a generic review task ready to edit and save.

## Acceptance criteria

- A learner can follow the link from private mentoring feedback with a published reference.
  The existing planner opens with a generic title and an editable date and recurrence.
- Opening or leaving the form makes no task. Saving uses the existing owner-only task
  editor. The navigation contains neither the mentor request nor the assigned reference.
- The mentor keeps the existing feedback editor. Adding a private task grants them no
  task access and changes no feedback or learning progress.

## Data

- **Stored:** Nothing on navigation. On explicit save, the existing encrypted personal task.
- **Encrypted:** Task text and state use the existing client key and task location.
- **Consent:** The learner chooses whether to create the task and what it contains.
- **Retention:** Existing planner deletion and account erasure apply.
- **Access:** The existing private planner checks the owner and audits reads.
- **Sent outside:** Nothing.
