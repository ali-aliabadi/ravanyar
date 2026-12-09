---
id: SPEC-0277
title: Download a private calendar reminder for a dated assigned exercise
status: draft
goal: 2
data: clinical
---

# Download a private calendar reminder for a dated assigned exercise

Supports MVP capability 11. The client can export a generic calendar reminder for one
unfinished therapist-assigned exercise with a due date. It also works for individual
occurrences from a daily assignment.

## Acceptance criteria

- The booked client chooses a Tehran time and alert offset for their own exercise.
  Undated, completed and elapsed reminders are unavailable.
- The file contains a generic title, time, alarm and stable opaque calendar identifier.
  It omits the exercise text, booking, clinician and exercise identifiers.
- Personal planner downloads keep their existing date and alarm behaviour. Importing a
  downloaded reminder remains an explicit choice by the client.

## Data

- **Stored:** No new data. The existing exercise supplies the due date and completion state.
- **Encrypted:** The exercise remains encrypted under the client key and row location.
- **Consent:** The client explicitly requests each file and chooses whether to import it.
- **Retention:** The application retains no file. Existing exercise retention applies.
- **Access:** Only the booked client can generate it. The read is audited and non-cacheable.
- **Sent outside:** Nothing is sent by Ravanyar to a calendar provider.
