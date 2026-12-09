---
id: SPEC-0346
title: Show what a therapist must complete before submitting their profile
status: draft
goal: 1
data: identifying
---

# Show what a therapist must complete before submitting their profile

The therapist sees which saved fields or documents are missing before
requesting review. This serves MVP capability 23.

## Acceptance criteria

- Draft and rejected profiles show missing requirements using the server checks for the saved name, professional title, fee and licence.
- The button is available when the saved profile meets the requirements and has no unsaved edits. Submission still requires the therapist to choose it.
- Submission, edits and credential changes check state under the same account lock. A submitted application cannot lose its required licence through a concurrent edit.
- After submission, the readiness checklist gives way to the existing review status. Reviewer and public profile responses keep their existing fields.

## Data

- **Stored:** Nothing new. Requirements are computed from existing saved fields and credential types.
- **Encrypted:** Existing encrypted credentials are unchanged. Computing readiness does not open the credential file.
- **Consent:** The therapist still explicitly submits for review.
- **Retention:** The checklist is computed on demand and never saved.
- **Access:** Only the therapist's own profile endpoint returns the requirement codes, with `no-store`.
- **Sent outside:** Nothing.
