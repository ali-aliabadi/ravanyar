---
id: SPEC-0071
title: Schedule a daily series of private planner tasks
status: draft
goal: 2
data: clinical
---

A client can schedule a personal task every day for a selected number of occurrences.
Daily and weekly series use the same private calendar and support individual completion,
editing and cancellation of unfinished future occurrences.

## Acceptance criteria

- [ ] A daily series creates an occurrence on each consecutive Tehran calendar date.
- [ ] All dates must fit the existing scheduling window.
- [ ] Daily or weekly recurrence is explicit. Existing weekly and one-time tasks behave as before.
- [ ] Editing a single occurrence keeps its recurrence label and series identity.
- [ ] The client can stop future incomplete occurrences while keeping completed entries.

## Data

- **Stored:** The existing encrypted personal task payload adds its recurrence cadence. The series UUID and day blind indexes remain unchanged.
- **Encrypted:** The title, due date, cadence and completion are sealed with the client's data key and the task UUID as associated data.
- **Consent:** The client explicitly chooses recurrence and can stop or delete tasks.
- **Retention:** Until the client deletes an occurrence, stops the unfinished series, or deletes the account.
- **Access:** Only the client. Reads continue to use the scoped planner grant.
- **Sent outside:** Nothing.
