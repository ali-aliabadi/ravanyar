---
id: SPEC-0083
title: Choose which devices start on when joining a call
status: draft
goal: 1
data: clinical
---

The waiting room lets participants choose whether to start the call with their camera
or microphone enabled. Someone can join with both off and turn them on later.

## Acceptance criteria

- [ ] Changing either choice requests no device access and sends no media.
- [ ] Joining respects both choices. A disabled device is left untouched until explicitly enabled.
- [ ] The in-call buttons reflect actual media state after permissions or device errors.
- [ ] Optional device tests and session AI consent remain independent of the join choices.

## Data

- **Stored:** Nothing. The two choices are kept in the current waiting room only.
- **Encrypted:** No device settings are transmitted. Live session media uses the existing call transport.
- **Consent:** The participant explicitly joins. Test controls request local access only. Neither action grants recording or AI consent.
- **Retention:** Choices reset on leaving the waiting room. Device checks release their streams immediately.
- **Access:** Only the participant sees their choices. Device identifiers are not collected.
- **Sent outside:** No additional data. Live media remains subject to the existing call permission and consent rules.
