---
id: SPEC-0282
title: Flag a section for correction in learning pack review
status: draft
goal: 4
data: identifying
---

# Flag a section for correction in learning pack review

Supports capability 21. The assigned reviewer can attach one optional correction
category to a request for changes: sources, objectives, wording or usage rights.
The editor sees the category with the decision before revising the draft.

## Acceptance criteria

- The existing draft and reviewer checks apply. Unknown categories and a category
  submitted with an approval fail. Older callers can still request changes without one.
- Only the assigned reviewer and editors see the category. The public listings,
  learner access and published editions omit it.
- Changing the draft revision, approving it, reassigning, removing the assignment or
  erasing the reviewer clears the category. Publication still requires any existing
  review for the exact revision to be approved.

## Data

- **Stored:** a preset editorial category linked to the existing draft assignment.
- **Encrypted:** the category is a fixed enum. No free text or new identifier is stored.
- **Access:** the existing administrator and assigned-reviewer routes only.
- **Consent:** the reviewer chooses whether to submit a category with the verdict.
- **Retention:** only the current request for changes carries a category. Approval,
  revision changes, reassignment and reviewer erasure clear it.
- **Sent outside:** none.
