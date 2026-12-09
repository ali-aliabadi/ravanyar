---
id: SPEC-0219
title: See prior exercise progress during session preparation
status: draft
goal: 1
data: clinical
---

# See prior exercise progress during session preparation

Supports MVP capability 1. The therapist can see the number of exercises
assigned in the most recent closed session with this client and how many the
client marked complete.

## Acceptance criteria

- Opening the previous-session panel shows completion counts for the same
  therapist and client, even when no confirmed follow-up note exists.
- The lookup uses the immediate prior booked session and the existing
  closed-session boundary. It skips accessing exercise payloads for
  unrelated clients and therapists.
- The response omits exercise text and media. Reading exercise progress is
  covered by the existing exercise access grant and audit.
- Existing follow-up text and empty responses keep their behavior.

## Data

- **Stored:** No new clinical records. Read the encrypted exercises assigned
  within the previous session.
- **Encrypted:** Existing exercise text and completion remain protected by
  the client's key and row-bound associated data.
- **Access:** The approved therapist assigned to both sessions can read the
  counts for this client. Owner-only exercise completion remains separate.
- **Consent:** Uses the existing care relationship and assignment access.
- **Sent outside:** Nothing.
- **Retention:** Existing exercise retention and account deletion apply.
