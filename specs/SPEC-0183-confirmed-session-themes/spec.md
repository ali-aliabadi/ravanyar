---
id: SPEC-0183
title: Track therapist-confirmed recurring session themes
status: draft
goal: 1
data: clinical
---

# Track therapist-confirmed recurring session themes

Supports capability 1. Therapists can label confirmed session notes with a small
set of topics and see recurring topics when preparing to meet the same client.

## Acceptance criteria

- An approved therapist can set or clear topics on their own confirmed notes.
  The associated client can read these topics with the private note.
- For a booked follow-up, preparation counts labels across the five most recent
  finished sessions with confirmed notes from this same therapist and client.
  Only topics recorded in at least two of those sessions appear.
- Count only labels explicitly selected by the therapist on eligible notes.
- Each read checks access to the specific note and records the existing clinical
  audit event. The labels stay in the confirmed note and preparation views.

## Data

- **Stored:** One optional set of therapist-selected topic codes on a session note.
- **Encrypted:** The client's data key seals the topics with note and field binding.
- **Access:** The client and approved session therapist can read confirmed labels.
  Recurrence is visible only to the approved therapist for a booked follow-up.
- **Consent:** The therapist deliberately saves the labels on a confirmed note.
  Existing client privacy and note permissions apply.
- **Retention:** Labels follow the note's retention and erasure. The repeated-topic
  tally is calculated on demand and is never retained.
- **Sent outside:** Nothing. No LLM receives the topic labels or associated records.
