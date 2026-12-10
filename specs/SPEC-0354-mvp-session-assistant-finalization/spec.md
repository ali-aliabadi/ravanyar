---
id: SPEC-0354
title: Finish outstanding transcription before drafting a session note
status: draft
goal: 1
data: clinical
---

# Finish outstanding transcription before drafting a session note

When a call ends normally, the session assistant finishes processing audio it
already accepted before it drafts the note. This supports MVP capability 1.

## Acceptance criteria

- Ending a call stops room capture and disconnects the assistant. The draft waits for any full segment already being transcribed and for the remaining buffered audio.
- Withdrawing consent stops capture and leaves the room without starting another request or drafting a note. Existing checks still run before committing a transcript or draft.
- A connection error or worker cancellation cleans up capture tasks and leaves the room. No additional recipient or persistence is introduced.

## Data

- **Stored:** No change to note or transcript storage. No audio is stored.
- **Encrypted:** Existing session note encryption applies.
- **Access:** Existing per-session verification and note review apply.
- **Consent:** The worker continues to check both participants' per-session consent at each stage.
- **Retention:** Existing session retention applies. Audio is held in memory only while a task is processing it.
- **Sent outside:** No new recipient. Only existing pre-launch, allowlisted calls can use the configured provider.
