---
id: SPEC-0018
title: Record a private voice entry in the journal
status: draft
goal: 2
data: clinical
---

## Problem

Clients can write journal entries, but cannot keep a voice reflection between sessions.

## Outcome

From the private journal, a client can explicitly start a short recording, stop it, replay it,
and choose to save or discard it. Saved entries can be opened and played only by their author.

## Scope

Opus audio in Ogg or WebM, limited to two minutes in the recorder and two MiB in the upload.
Browsers that cannot record either format still support text entries. Transcription, analysis
and sharing are separate work.

## Acceptance criteria

- [ ] Recording starts only after a click. The microphone is released on stop, navigation or timeout.
- [ ] A draft stays in browser memory until the client chooses Save. Discard never uploads it.
- [ ] The server checks size and media headers, encrypts the audio and allows only its owner to
  retrieve the non-cacheable response. Other clients and therapists cannot access it.
- [ ] Deleting the entry or account removes the stored audio. Text entries continue to work.
- [ ] The deployed recorder defaults to disabled until the operator applies the streaming
  upload rule and enables new recordings. Existing playback remains available.

## Data

- **Stored:** Entry UUID, creator link, creation time, allowed audio format and encrypted audio.
- **Encrypted:** Audio encrypted under the client's data key with entry-specific associated data.
- **Consent:** The client grants microphone access and explicitly chooses whether to save each clip.
- **Retention:** Unsaved clips live only in the browser until discarded or navigation. Saved audio is
  removed when the entry or account is deleted.
- **Access:** Owner only, with an audit-log entry on playback reads. The server never parses or transcodes the audio.
- **Sent outside:** Nothing beyond Ravanyar's authenticated storage. No audio goes to an AI model.
