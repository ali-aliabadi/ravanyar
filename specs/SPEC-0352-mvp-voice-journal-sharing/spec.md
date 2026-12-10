---
id: SPEC-0352
title: Share one voice journal recording with a verified therapist
status: draft
goal: 2
data: clinical
---

# Share one voice journal recording with a verified therapist

A client can explicitly share a selected recording with the verified therapist
from a finished appointment. The audio grant is separate from sharing a text
note and supports MVP capability 16.

## Acceptance criteria

- The confirmation identifies the recording, therapist and access duration. The client opts in to a time-limited share for that recording alone.
- The selected verified therapist can play the recording from their received items. Attached text, private category and owner APIs remain private. Old text consents cannot authorize audio playback.
- The owner can see and withdraw the grant from the journal or active record permissions. Expiry, withdrawal, deletion or a revoked therapist verification blocks new reads.
- Recording and playback stay private by default. The therapist explicitly opens a recording, and closing or leaving the view clears its player.

## Data

- **Stored:** Existing share row with opaque recording and appointment IDs, audio-specific consent version and timestamps. No second recording is stored.
- **Encrypted:** The recording stays encrypted under the owner's data key with the existing entry location.
- **Access:** Only the owner and the verified recipient of a live grant can open the audio through their respective endpoints. Successful reads use the existing journal access audit.
- **Consent:** A fresh confirmation names the therapist and limited duration and grants access to the audio alone. It does not authorize transcription or share any text.
- **Retention:** Withdrawal and expiry block new reads. The platform cannot erase media already retrieved by a recipient. Deleting the recording removes its grant.
- **Sent outside:** The authorized therapist receives the selected audio from Ravanyar on request. No AI, messaging provider or other external recipient receives it.
