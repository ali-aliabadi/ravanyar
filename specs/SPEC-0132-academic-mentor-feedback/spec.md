---
id: SPEC-0132
title: Publish a private educational next step after mentoring
status: draft
goal: 3
data: identifying
---

After a confirmed academic appointment's scheduled window ends, its mentor
can publish one educational next step. The learner sees it beside that
session in their private academic history.

## Acceptance criteria

- [ ] Feedback is available only after the scheduled session ended.
- [ ] Only the verified mentor of that appointment can select, publish,
  revise or withdraw feedback.
- [ ] Only the two participants can read it. The learner sees a fixed
  educational category and its update date.
- [ ] This form contains no case narratives, file uploads or free text.

## Data

- **Stored:** A fixed learning category and update timestamp on the academic session.
- **Encrypted:** The category uses the learner's key and request-bound field location.
- **Consent:** The mentor explicitly publishes the learning next step to this
  participant in the existing academic relationship.
- **Retention:** Retraction removes the category. Either account's erasure
  removes the academic request and feedback.
- **Access:** Scoped to the learner and assigned verified mentor. Reads are audited.
- **Sent outside:** Nothing.
