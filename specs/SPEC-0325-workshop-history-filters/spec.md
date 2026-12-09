---
id: SPEC-0325
title: Find active and attended workshop registrations
status: draft
goal: 2
data: identifying
---

# Find active and attended workshop registrations

The learner's private registration history can show active workshops or
finished workshops with recorded attendance. This supports follow-up in
capabilities 9 and 11.

## Acceptance criteria

- The list offers all registrations, active workshops and attended finished workshops.
- Active and attended views exclude cancelled registrations and withdrawn workshops.
- The selected filter applies before pagination. Attendance and follow-up permissions are unchanged.

## Data

- **Stored:** Nothing new. Existing registration, attendance and event timing are reused.
- **Encrypted:** The list does not read handout text, feedback or attendance codes to filter.
- **Consent:** The signed-in learner chooses their own view.
- **Retention:** The filter is temporary and creates no separate history.
- **Access:** A learner can filter only their own registrations.
- **Sent outside:** Nothing.
