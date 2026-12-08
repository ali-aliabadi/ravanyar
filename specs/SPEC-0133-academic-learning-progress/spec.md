---
id: SPEC-0133
title: Let learners record private progress on mentoring feedback
status: draft
goal: 3
data: identifying
---

Learners can mark their own progress on a published academic next step.
Changing the mentor's feedback starts a fresh progress record.

## Acceptance criteria

- [ ] A learner can set or clear one private progress choice on their own
  currently published academic recommendation.
- [ ] The mentor cannot read or change the learner's choice.
- [ ] Changes and retractions remove progress for the superseded recommendation.
  A stale browser cannot attach an old choice to a newly published next step.
- [ ] Repeating an unchanged recommendation preserves the existing choice.

## Data

- **Stored:** Optional fixed progress choice attached to a mentoring request.
- **Encrypted:** The choice uses the learner's key and binding to the request
  and its current published feedback revision.
- **Consent:** The learner chooses and may remove the saved mark. No sharing is implied.
- **Retention:** Clearing progress, replacing feedback, or deleting the request
  removes the choice.
- **Access:** The learner alone sees and sets the choice. Reads are audited.
- **Sent outside:** Nothing.
