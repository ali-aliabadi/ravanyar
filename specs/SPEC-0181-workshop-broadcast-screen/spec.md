---
id: SPEC-0181
title: Teach and attend a workshop in the browser
status: draft
goal: 4
data: identifying
---

# Teach and attend a workshop in the browser

Connect capability 9's live educational workshop to the organizer and registration
screens using the approved workshop broadcast API.

## Acceptance criteria

- The organizer can open the classroom from a published online or hybrid workshop,
  review the current live-sharing notice, and explicitly start the broadcast.
- The organizer controls camera and microphone independently. Both start off.
- An attendee can watch from their active registration without granting any media
  permissions and can enable playback if the browser blocks autoplay.
- The screen handles waiting, reconnecting, server closure, and unavailable broadcasts.
  Leaving the app route, signing out, or closing the tab disconnects local media.
- The organizer can end the broadcast for all participants.

## Data

- **Stored:** The browser only keeps the room credential in memory for the connection.
- **Encrypted:** The existing same-origin TLS signaling and encrypted WebRTC transport.
- **Access:** The API checks the organizer's approval and the attendee's registration.
- **Consent:** Show the versioned broadcast notice before the organizer starts. Camera
  and microphone are individually enabled. There is no attendee capture or recording.
- **Retention:** Disconnect and clear the rendered media on exit. No new browser storage.
- **Sent outside:** The organizer's live media goes through self-hosted LiveKit.
