---
id: SPEC-0147
title: Shared session feedback inbox
status: draft
goal: 3
data: clinical
---

# Shared session feedback inbox

Source: capability 18, Professional Quality & Feedback.

## Requirements

- An approved therapist can find active ratings that clients explicitly shared
  from the session summary area without opening each appointment.
- Show the appointment date and acknowledgment state. Default to
  unacknowledged ratings and offer a view of all active shares.
- Opening an item uses the existing consent-bound rating view and its audit.
- Withdrawn, replaced, cancelled and erased shares disappear on refresh.
  The inbox returns no client names, scores, clinical text or public statistics.

## Data

- **Stored:** no new data. The inbox uses previously shared ratings and their
  existing acknowledgment state.
- **Encrypted:** the inbox does not read the encrypted scores. It selects an
  opaque booking ID and existing appointment and acknowledgment timestamps.
- **Access:** the same approved therapist to whom the client shared the rating
  for that booking. The API is private and uncached.
- **Consent:** the existing per-rating sharing grant must be active. Editing,
  withdrawing, or deleting a rating removes the inbox item.
- **Retention:** no new persisted list or cache.
- **Sent outside:** none. No data is published or shared with another account.
