---
id: SPEC-0022
title: Recommend Explore resources from explicitly chosen topics
status: draft
goal: 2
data: clinical
---

## Outcome

A client can save explicitly selected topics to see matching educational resources in Explore.
The general catalog and its topic filter remain available. Clearing saved topics turns
recommendations off on the account.

## Acceptance criteria

- [ ] A new account starts with zero saved topics and no recommendations.
- [ ] Saving topics matches catalog entries only against those selections.
- [ ] Topic filtering is independent of saved preferences. Clearing preferences removes them
  and recommendations no longer appear.
- [ ] Only the client can retrieve or change their topics. Unknown topic IDs are rejected.

## Data

- **Stored:** Explicitly selected topic IDs. No reading history, journal or assessment content.
- **Encrypted:** Topic IDs are encrypted under the client's key with account and field binding.
- **Consent:** The client chooses which topics to save and can clear all selections.
- **Retention:** Clearing preferences removes the stored field. Account deletion removes it and
  shreds the data key.
- **Access:** Owner only. Saved preference reads are non-cacheable and audited without the topics.
- **Sent outside:** No preferences are sent to publishers, therapists, analytics or AI services.
