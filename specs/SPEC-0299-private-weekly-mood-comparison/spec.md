---
id: SPEC-0299
title: Compare two weeks of private mood check-ins
status: draft
goal: 2
data: clinical
---

# Compare two weeks of private mood check-ins

Supports reviewing mood history in MVP capability 16. Within the existing
14-day journal view, the client can see how often they chose each label in
the first and second weeks.

## Acceptance criteria

- Show counts for labels the client chose within the displayed window.
  Each column covers seven Tehran dates and shows its date bounds.
- The display recomputes for history navigation, edits and deletion.
  Empty windows keep the ordinary empty state.
- The calculation is a count of selections in the browser. There is no
  score, interpretation, recommendation or sharing action.

## Data

- **Stored:** No new data is stored.
- **Encrypted:** Existing mood rows stay encrypted at rest.
- **Consent:** The client deliberately records or removes a label as before.
- **Retention:** Closing the existing panel discards its comparison and daily rows.
- **Access:** The existing owner-only, audited and no-store history request is used.
- **Sent outside:** No selection or calculation goes to any provider.
