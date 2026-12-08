---
id: SPEC-0177
title: Allocate appointment and mentoring rooms through LiveKit room control
status: draft
goal: 1
data: clinical
---

# Allocate appointment and mentoring rooms through LiveKit room control

Supports capabilities 2 and 24. The app creates a room before issuing its
participant token, under the same authorization and time window used for joining.
This prepares the server to require explicit room creation.

## Acceptance criteria

- A booked participant can receive a token only after the authorized room is
  provisioned. The API returns a retryable error if provisioning fails.
- The booking or mentoring request is locked while the room is allocated so a
  concurrent cancellation cannot leave a newly issued token for a closed session.
- Participant tokens grant access only to their room and never carry room
  creation privileges.
- The control request uses the configured first-party LiveKit service as a fixed
  destination. It carries only an opaque room ID and control grant.
- The call token is returned in a non-cacheable response.

## Data

- **Stored:** No new data. The appointment and mentoring records continue to
  determine who can join and when.
- **Encrypted:** The existing WebRTC media transport and consent are unchanged.
- **Access:** Only an authorized participant in the existing session window
  can request a token. Only the server can send the room-control grant.
- **Consent:** Requesting a token neither starts a microphone nor changes any
  session recording consent.
- **Retention:** The control service creates an ephemeral room and returns status.
  The app retains no response transcript, token or media.
- **Sent outside:** Only first-party LiveKit room control on the configured host.
