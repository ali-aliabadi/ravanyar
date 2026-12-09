---
id: SPEC-0341
title: Revalidate private care views on browser restoration
status: draft
goal: 1
data: clinical
---

# Revalidate private care views on browser restoration

The browser clears the rendered care view before it can be kept for back or
forward navigation. Resuming the restored page rechecks the account before
opening private content. This supports the private care record, journal and
therapist assignments in the MVP.

## Acceptance criteria

- Leaving a record, note, journal, referral, exercise, planner, or therapist preparation view clears and hides its rendered clinical content.
- Restoring one of those views from browser history fetches the current signed-in account before any clinical screen loads. An expired or revoked session returns to sign-in.
- An active session can return to the same view. Existing navigation and backend authorization are preserved.

## Data

- **Stored:** Nothing new. Private page content is removed from the restored document until loaded again.
- **Encrypted:** Existing session and clinical data protection applies.
- **Consent:** Existing current consent and authorization checks run during revalidation.
- **Retention:** No new browser storage. A departed page keeps no rendered care view.
- **Access:** Only the current authenticated account can fetch clinical content from its ordinary endpoints.
- **Sent outside:** Nothing.
