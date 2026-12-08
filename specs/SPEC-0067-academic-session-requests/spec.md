---
id: SPEC-0067
title: Request an academic session from an opted-in mentor
status: draft
goal: 3
data: identifying
---

Learners can send a request about one of a mentor's listed academic topics. The mentor
can indicate willingness to meet or decline. The learner can check the reply and withdraw
the request. Agreement is preliminary, with appointment scheduling to follow separately.

## Acceptance criteria

- [ ] A learner can request only a topic currently listed by an approved mentor.
- [ ] A retry for the same open request does not create another request.
- [ ] The learner can see and withdraw their request. Only the selected mentor can reply.
- [ ] Withdrawing the mentor listing prevents new requests and new acceptances.
- [ ] No free-text case details, contact information, clinical booking or external notification are involved.

## Data

- **Stored:** Opaque participant IDs, academic topic enum, status and creation timestamp.
- **Encrypted:** No identifying text, clinical information or contact fields are stored.
- **Consent:** The learner explicitly sends the selected topic to the selected mentor. Either side can delete their account, and the learner can withdraw an open request.
- **Retention:** Account erasure for either participant removes the requests.
- **Access:** Only the learner and selected mentor. The mentor receives the academic topic and request status without the learner's identity or contact details.
- **Sent outside:** Nothing.
