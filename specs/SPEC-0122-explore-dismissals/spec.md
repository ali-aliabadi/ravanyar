---
id: SPEC-0122
title: Let clients dismiss individual Explore recommendations
status: draft
goal: 2
data: clinical
---

Clients who opted into topic recommendations can dismiss a given source and
restore it from their preference settings. The catalog and clinician
assignments remain accessible.

## Acceptance criteria

- [ ] Clients can hide a source recommended under one of their chosen topics.
- [ ] Hidden sources stay out of recommendations across visits and can be restored.
- [ ] General browsing and explicit catalog filters still show those sources.
- [ ] Turning off recommendations clears saved topics and hidden sources.
- [ ] Dismissals are private and independent of reading progress and feedback.

## Data

- **Stored:** Only the IDs the client explicitly hides.
- **Encrypted:** Client-key encryption binds the dismissal array to its account and field.
- **Consent:** Dismissal is proactive and reversible. No preference is inferred.
- **Retention:** Turning off recommendations or deleting the account erases the field.
- **Access:** Only the client reads or changes their dismissals. Reads use the Explore audit purpose.
- **Sent outside:** No preferences or events are sent to other users or outside services.
