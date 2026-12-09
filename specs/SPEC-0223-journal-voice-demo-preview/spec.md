---
id: SPEC-0223
title: Preview a voice recording on the device in staging
status: draft
goal: 2
data: clinical
---

# Preview a voice recording on the device in staging

Supports MVP capability 16. The pre-launch demo can show microphone
permission, recording, playback and discard while voice uploads are off.

## Acceptance criteria

- When pre-launch is active and uploads are off, the journal offers a
  browser-only voice preview after the user chooses to record.
- Preview recording stops on request, at the existing time limit or when
  leaving the page. Discard and navigation release the local recording.
- Preview mode has no save control and performs no audio upload. The
  configured upload mode still supports explicit save.
- The preview is unavailable on a launch environment with uploads off.

## Data

- **Stored:** Nothing in preview mode. The recording stays in the current
  page's memory.
- **Encrypted:** Preview audio never reaches database or file storage.
- **Access:** The signed-in journal owner's browser.
- **Consent:** Recording starts after a user click and browser permission.
- **Sent outside:** Nothing. Preview mode has no audio request.
- **Retention:** Discard or leaving clears the media. Stopping releases the
  microphone.
