---
id: SPEC-0281
title: Let clients and therapists check devices before booking
status: draft
goal: 1
data: clinical
---

# Let clients and therapists check devices before booking

Supports capabilities 2 and 23 and the pre-session device check shown in the
workflow image. Both start guides link to camera and microphone permission checks
that work before a reservation and outside its waiting-room window.

## Acceptance criteria

- Opening the guide or its device screen opens neither device. Each test requests
  only its chosen device on click and reports granted or unavailable access.
- The test stops every track as soon as the browser supplies it, including after
  leaving the page. Navigating back shows a fresh status.
- The test requests no session token or live media connection. The same controls
  remain available in the waiting room and leave join preferences independent.

## Data

- **Stored:** nothing. The chosen local media stream is opened long enough to test permission.
- **Encrypted:** no test media leaves the browser or persists in storage.
- **Access:** the current browser page shows the result and collects no device identifier.
- **Consent:** each button and the browser permission prompt govern only its test.
- **Retention:** all tracks stop immediately. On-page status disappears on navigation.
- **Sent outside:** none. The test does not connect to the call provider.
