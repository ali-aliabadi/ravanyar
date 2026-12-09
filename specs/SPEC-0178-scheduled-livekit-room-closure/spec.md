---
id: SPEC-0178
title: Close LiveKit rooms when their authorization ends
status: draft
goal: 1
data: clinical
---

# Close LiveKit rooms when their authorization ends

Supports capabilities 2 and 24. The service records when each explicitly created
room must close, then shuts it down independently of participant browsers.

## Acceptance criteria

- An authorized application room records a scheduled end time without storing media
  or participant details. Each create request uses the same identifier for its session.
- Cancellation, moving a session and participant account erasure schedule immediate
  closure of any affected active rooms. Closing is retried after a control service failure.
- A worker closes rooms after their authorized end time and never reopens a closed
  room. Natural expiry does not require an open browser.
- The AI assistant's existing consent requirement applies. It waits for an allocated
  appointment room before attempting to connect.

## Data

- **Stored:** An opaque room UUID and timing metadata for scheduled and confirmed
  closure. No participant, token, recording, transcript or room event history is kept.
- **Encrypted:** Call media follows the existing encrypted transport. Room timing and
  opaque identifiers are operational scheduling data.
- **Access:** The worker holds the existing first-party LiveKit control credential.
  A browser has no worker or room creation authority.
- **Consent:** Opening a room does not change recording or assistant consent.
- **Retention:** The room-control record lasts while the room may exist. Confirmed
  closure records are removed after the short operational retention window.
- **Sent outside:** First-party LiveKit receives the opaque room ID to close.
