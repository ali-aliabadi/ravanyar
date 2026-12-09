---
id: SPEC-0236
title: Attach a published reading or fictional case to mentoring feedback
status: draft
goal: 3
data: identifying
---

An approved mentor can include one published educational reference in
the structured follow-up to an ended mentoring session.

## Acceptance criteria

- [ ] A mentor can attach a research reading or fictional case selected
  from the existing collection.
- [ ] The intended learner sees the link alongside the next step.
- [ ] Changing or removing the reference starts a fresh progress record.
  Repeating unchanged feedback and older status-only saves preserve progress.
- [ ] Feedback remains private to the mentoring pair.

## Data

- **Stored:** An optional published material identifier alongside the existing educational next step.
- **Encrypted:** The feedback uses the learner's key with its existing request-bound associated data.
- **Access:** The assigned verified mentor and learner read the recommendation. Private progress still belongs to the learner.
- **Consent:** The mentor explicitly publishes the learning follow-up. The learner chooses whether to open it.
- **Sent outside:** None.
- **Retention:** Renewing or withdrawing feedback resets the prior recommendation and progress. Account deletion keeps its existing behavior.
