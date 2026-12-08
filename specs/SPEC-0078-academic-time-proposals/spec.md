---
id: SPEC-0078
title: Suggest a time for an accepted academic request
status: draft
goal: 3
data: identifying
---

Once a mentor accepts an academic request, they can tell the learner when they are
available. The request displays the suggested time in Tehran time.

## Acceptance criteria

- [ ] Only the assigned mentor can add or replace the suggestion, after accepting a listed topic.
- [ ] A suggested time needs an explicit time zone and must fall within the next 60 days.
- [ ] The mentor can clear the suggestion. Withdrawing the request clears it automatically.
- [ ] Only the participants can read it. Existing requests open without a suggestion.
- [ ] Confirmed booking, calendar holds and meeting links require a separate step.

## Data

- **Stored:** One optional timestamp on the existing request shared by its opaque participant IDs.
- **Encrypted:** The new value is a timestamp. No identifying or clinical text is collected.
- **Consent:** The learner starts the academic request and the mentor explicitly submits the time to that learner.
- **Retention:** Clearing the proposal or withdrawing the request removes the time. Account erasure removes the request.
- **Access:** The requesting learner and the selected mentor only.
- **Sent outside:** Nothing.
