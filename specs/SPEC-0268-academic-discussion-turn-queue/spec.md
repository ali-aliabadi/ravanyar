---
id: SPEC-0268
title: Manage an opt-in speaking order for in-person academic workshops
status: draft
goal: 3
data: identifying
---

# Manage an opt-in speaking order for in-person academic workshops

Supports capabilities 10 and 24. An enrolled learner can ask for a speaking turn during an
in-person discussion of a research reading or fictional case. The organizer can call one turn
at a time in submission order. The learner sees the invitation in their own registration.

## Acceptance criteria

- The queue works only during a published, in-person academic workshop with an approved
  organizer. Only active learners can request a turn, after confirming the current notice.
- One current request per learner, with withdrawal at any stage. Attendees read only their
  own state. The organizer sees only the next and current opaque ticket, never participant
  names, clinical information, writing, or attendance details.
- An organizer cannot skip the queue, call two learners at once, or manage another workshop.
  Completing a turn removes it. Access ends when the workshop ends or is withdrawn.

## Data

- **Stored:** Opaque ticket ID, existing registration reference, request and call timestamps,
  and the accepted disclosure version.
- **Encrypted:** No identifying field or clinical content is added. The existing opaque
  registration link stays internal. No audio, writing or media is captured.
- **Consent:** A learner deliberately agrees to the notice and can withdraw the turn.
- **Retention:** Delete on withdrawal, completion, workshop removal, account deletion, or
  the scheduled cleanup after the workshop ends.
- **Access:** The enrolled learner reads their own turn state. The approved organizer sees
  only unlinked opaque tickets needed to moderate the current queue.
- **Sent outside:** Nothing.
