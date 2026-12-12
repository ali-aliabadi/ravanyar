---
id: SPEC-0360
title: Limit staging navigation to the eight MVP capabilities
status: draft
goal: 1
data: clinical
---

## Problem

Staging exposes later product phases alongside the care workflows under review.

## Outcome

One hardcoded frontend flag keeps the first two phases visible by default.
These are session notes (1), online care and payment (2), care records (3),
onboarding (23), Explore (4), source-linked questions (5), planning and
exercises (11), and journaling (16).

## Scope

Cover all roles, nested links, bookmarks, reminders and mixed screens. Keep
urgent help, privacy controls, and administration for the included workflows.
Do not change API access rules, remove features or introduce a new chatbot.

## Acceptance criteria

- Each role sees only its MVP tabs. Hidden bookmarks fall back to an available
  screen without invoking the hidden renderer.
- Shared screens omit later features, including workshop events, assessment
  links, feedback, mentoring and non-appointment payment reviews.
- Clients can still see historical access and withdraw active shares without
  reopening hidden features. Switching the flag restores the full navigation.

## Data

- **Stored:** No new data. Existing withdrawal actions end the selected grant.
- **Encrypted:** No change to clinical payloads or keys.
- **Consent:** No new grant. Withdrawal still requires explicit confirmation.
- **Retention:** Existing expiry and erasure rules apply.
- **Access:** Existing owner checks and audit history remain in effect.
- **Sent outside:** Nothing new.
