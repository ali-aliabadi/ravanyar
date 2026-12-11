---
id: SPEC-0357
title: Draft text from a consented staging journal recording
status: draft
goal: 2
data: clinical
---

# Draft text from a consented staging journal recording

MVP capability 16 lets an allowlisted staging client turn one saved synthetic
recording into a private, editable draft using Gemini.

## Acceptance criteria

- Only the owner of the saved voice entry can grant or use a transcription
  consent. Each request presents the provider and asks for fresh consent.
- Use a versioned, five-minute, single-use grant. Canceling a grant prevents
  dispatch if it has not started, and discards the result if it is in flight.
  A request already handed off to the provider may finish there.
- Only the selected audio goes to the provider, alongside a fixed transcription
  instruction. The draft returns as plain text and is never saved automatically.
- Applying a draft preserves existing editor text. The user can edit the
  combined text, explicitly save it, or discard the draft.
- The feature requires pre-launch mode, configured Gemini, enabled voice
  uploads and an allowlisted client. Manual editing and playback remain
  available independently.

## Data

- **Stored:** Opaque entry and grant IDs, consent version, time granted, time
  used and time withdrawn. Audio and saved text use the original encrypted
  journal fields.
- **Encrypted:** No new audio or transcript storage. The existing per-owner
  journal encryption applies to explicitly saved text.
- **Access:** The client who owns the recording. The existing audited journal
  read covers access to the selected audio.
- **Consent:** Owner consent is specific to one clip and one provider request.
  No appointment consent or journal-sharing grant authorizes this processing.
- **Retention:** Grant history follows entry and account deletion. Unapplied
  drafts are transient. Revocation cannot recall audio already sent to Gemini.
- **Sent outside:** Allowlisted synthetic audio and a fixed instruction only.
