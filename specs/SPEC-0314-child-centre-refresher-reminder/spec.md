---
id: SPEC-0314
title: Schedule a private staff training refresher
status: draft
goal: 5
data: identifying
---

# Schedule a private staff training refresher

The adult staff completion record offers an optional calendar reminder to
revisit the material. This serves refresher training in capability 20.

## Acceptance criteria

- A learner who completed the current core checks can choose a date and time
  within the next 60 Tehran calendar days and download a one-time reminder.
- The file contains a generic label and the chosen time. It contains no
  learner, centre, course, results or credential details.
- Choosing a reminder does not change completion records or create a
  credential expiry date.

## Data

- **Stored:** No new persistent data. The selected date and time build the file.
- **Encrypted:** Existing completions remain sealed and are checked through the owner's grant.
- **Consent:** The learner chooses the time and separately imports the file.
- **Retention:** Future reminders belong to the learner's calendar. The app keeps no copy.
- **Access:** Only the authenticated learner with current core completions can create the reminder.
- **Sent outside:** Nothing by the app.
