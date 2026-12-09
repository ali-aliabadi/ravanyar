---
id: SPEC-0326
title: Introduce Ravanyar before sign-in
status: draft
goal: 1
data: none
---

# Introduce Ravanyar before sign-in

The new client journey begins with an introduction and installation before
the one-time code. Visitors can review either role's introduction on the
sign-in screen. This supports capability 23 and the onboarding workflow.

## Acceptance criteria

- The first sign-in screen offers separate client and therapist introductions and installation help.
- Both introductions use the bundled silent videos and include short written summaries.
- No video loads until its introduction opens. Requesting a code closes both introductions and pauses playback.
- The full role-specific guide remains available after sign-in.

## Data

- **Stored:** Nothing new.
- **Encrypted:** No personal data is added or read.
- **Consent:** Videos open on request. Existing sign-in and consent behavior is unchanged.
- **Retention:** Nothing new.
- **Access:** Visitors may view either public introduction.
- **Sent outside:** Nothing. The media is served from the application origin.
