---
id: SPEC-0080
title: Download a private calendar reminder for an academic session
status: draft
goal: 3
data: identifying
---

Either participant can download an iCalendar file for a future confirmed academic session.
The file has a generic title and a reminder 30 minutes before the session.

## Acceptance criteria

- [ ] Only participants can download the file, and only while the confirmation is active.
- [ ] The file contains the confirmed start and 30-minute duration in UTC with a private classification.
- [ ] The exported identifier is scoped to the participant and confirmation. No names, topics, clinical data or account IDs appear.
- [ ] Cancellation and withdrawal block additional downloads. Previously imported copies need to be removed in the calendar app.

## Data

- **Stored:** No additional data. The output reads the existing confirmation and its time.
- **Encrypted:** No new storage. Export omits identifying text and uses a keyed identifier.
- **Consent:** Download requires an explicit action from the participant.
- **Retention:** The server stores no files. A participant manages imported copies in their chosen calendar.
- **Access:** The selected mentor and the requesting learner only.
- **Sent outside:** The server sends the file only to the requesting participant.
