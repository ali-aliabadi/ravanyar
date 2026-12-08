---
id: SPEC-0025
title: Write a session summary without the AI assistant
status: draft
goal: 1
data: clinical
---

An approved therapist can write and explicitly publish a summary for their own finished
appointment, even if the AI assistant was off or its draft was discarded. The client sees the
confirmed summary in their record.

## Acceptance criteria

- [ ] An approved therapist sees recent eligible appointments after the call closes.
- [ ] Publishing a manual summary creates one confirmed record for the existing appointment.
- [ ] Requests for another therapist's appointment, a future appointment, or an appointment
  with an existing draft or confirmed summary cannot create a manual summary.
- [ ] Manual summaries require no AI consent because they do not call the assistant,
  store audio, or send content to a third party.

## Data

- **Stored:** The existing session note record with a confirmed summary and timestamps.
- **Encrypted:** The summary uses the client's data key and the existing per-note binding.
- **Consent:** Publishing explicitly tells the therapist that the client can see the summary.
  Any transcription still requires separate consent from both parties.
- **Retention:** Existing session note deletion rules apply. Publishing clears residual
  unconfirmed transcript content.
- **Access:** The client and the therapist already paired on the booking. Reads remain audited.
- **Sent outside:** No manual summary is sent to any provider.
