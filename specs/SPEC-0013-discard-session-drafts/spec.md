---
id: SPEC-0013
title: Discard an unconfirmed session summary
status: draft
goal: 1
data: clinical
---

## Problem

A therapist can edit or confirm an AI draft but cannot remove it when it is inaccurate or unwanted.

## Outcome

The booking's therapist can discard an unconfirmed draft and its transcript after confirmation
in the UI. A discarded draft disappears from lists and cannot be regenerated during the call.

## Scope

Discard a draft belonging to the therapist's booking. Keep confirmed summaries and ongoing
transcription outside this action.

## Acceptance criteria

- [ ] The booking's therapist can discard a draft and all its encrypted content. A second
  discard of the same draft succeeds without changing any other data.
- [ ] Draft reads and lists omit discarded drafts, including after AI consent is turned off and on.
- [ ] Client, unrelated therapist and confirmed-summary deletion attempts are refused.
- [ ] The assistant does not rejoin a discarded note's room and ordinary expiry removes the marker.

## Data

- **Stored:** A booking-linked discarded marker with no transcript, draft, or confirmation content.
- **Encrypted:** Existing draft and transcript ciphertext are removed within the discard transaction.
- **Consent:** The original AI consent continues to govern other sessions. Discard is a separate therapist action for the specified draft.
- **Retention:** The existing 14-day expiry removes the marker. Account deletion removes it sooner.
- **Access:** Only the booking's therapist may discard. The marker and its contents are absent from read responses.
- **Sent outside:** Nothing. A discarded marker prevents the assistant from capturing again for that booking.
