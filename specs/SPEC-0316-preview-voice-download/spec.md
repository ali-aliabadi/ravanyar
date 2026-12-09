---
id: SPEC-0316
title: Save a journal recording preview on the current device
status: draft
goal: 2
data: clinical
---

# Save a journal recording preview on the current device

When the audio journal offers browser-only recording, the owner can explicitly
download the preview as a file. This supports voice capture in MVP capability 16
on pre-launch installations where server upload is off.

## Acceptance criteria

- A completed, playable preview can be downloaded after recording stops.
- The link offers an Ogg or WebM file with a generic name and explains that the
  copy is saved on the current device.
- The underlying preview is released when discarded or when leaving the journal.
- No network upload or server-side entry is created by the download.

## Data

- **Stored:** The browser holds the preview temporarily. A user-initiated download creates a local audio file.
- **Encrypted:** The service does not persist the preview. Storage for a downloaded file depends on the device.
- **Consent:** Recording and downloading are separate user actions.
- **Retention:** The app releases the preview on discard or navigation. The downloaded copy stays under the user's control.
- **Access:** The signed-in client and anyone the client gives access to the downloaded copy.
- **Sent outside:** Nothing by the app.
