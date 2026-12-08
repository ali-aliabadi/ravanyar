---
id: SPEC-0136
title: Filter the private care timeline by event type
status: draft
goal: 1
data: clinical
---

The client can narrow their timeline to one kind of event and still page
through all matching records.

## Acceptance criteria

- [ ] Clients can filter to confirmed notes, assessments, care goals, exercises,
  and either referral access event.
- [ ] Filtering applies before pagination. Clearing it brings all events back.
- [ ] Links still reach the matching scoped screens.
- [ ] Only event metadata is used. Account boundaries and the existing audit
  and no-store behavior still apply.

## Data

- **Stored:** Nothing new.
- **Encrypted:** Existing clinical details stay encrypted. The filter contains
  only an event type.
- **Consent:** The client chooses how to view their own records.
- **Retention:** No saved filter or additional care data.
- **Access:** Per-client scope and existing timeline audit remain in effect.
- **Sent outside:** Nothing.
