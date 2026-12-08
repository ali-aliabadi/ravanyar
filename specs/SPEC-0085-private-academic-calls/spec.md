---
id: SPEC-0085
title: Join a confirmed academic session online
status: draft
goal: 3
data: identifying
---

Learners and mentors can join an online call for their confirmed academic session.
The academic room is separate from clinical appointments and uses the existing camera
and microphone preparation controls.

## Acceptance criteria

- [ ] Only the two active participants can receive a join token during the confirmed session window.
- [ ] Join tokens expire within 90 seconds and identify participants only as learner or mentor.
- [ ] A new confirmation gets a different room. Cancellation and withdrawal block new tokens and request disconnection from LiveKit.
- [ ] The academic call shows no clinical recording, AI consent or clinical record controls.

## Data

- **Stored:** No additional records. The room name is derived from the existing request and confirmation time.
- **Encrypted:** Calls use the existing encrypted WebRTC transport. The token contains a keyed opaque room ID and a role.
- **Consent:** Either participant explicitly joins and chooses which devices to enable. No recording or AI consent is inferred.
- **Retention:** No call media or transcripts are saved. Temporary room state is managed by LiveKit.
- **Access:** Only the requesting learner and selected mentor during the applicable time window.
- **Sent outside:** Media goes to Ravanyar's existing LiveKit server for real-time delivery to the other participant.
