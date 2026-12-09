---
id: SPEC-0333
title: Return to device setup after an online call disconnects
status: draft
goal: 1
data: none
---

# Return to device setup after an online call disconnects

An unexpected final disconnection leaves the participant with a direct route
back to preparation. This supports the connection recovery step in capability 2.

## Acceptance criteria

- During the join window, a final disconnection offers a return to preparation for the same call.
- Preparation after a disconnection starts with both capture controls off. Joining requires a new explicit action through the existing authenticated endpoint.
- The online and academic call paths retain their own authorization and in-room consent behavior. Expiration disables re-entry.

## Data

- **Stored:** Nothing new.
- **Encrypted:** No new personal or clinical data is read or written.
- **Consent:** Device access and consent use the existing controls. Opening preparation starts no media.
- **Retention:** The recovery control is temporary and follows the room window.
- **Access:** The existing server role and timing checks apply to every join.
- **Sent outside:** No new destination or media delivery.
