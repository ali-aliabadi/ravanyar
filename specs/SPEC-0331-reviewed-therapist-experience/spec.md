---
id: SPEC-0331
title: Display reviewed therapist experience on approved profiles
status: draft
goal: 1
data: identifying
---

# Display reviewed therapist experience on approved profiles

Therapists can include completed years of practice in the existing profile
review. This supports therapist selection and professional profile review in
capabilities 2 and 18.

## Acceptance criteria

- The therapist can leave years of practice blank, enter a whole number from 0 through 80, or clear the value.
- The reviewer sees the proposed value. Changing the value on an approved profile triggers existing re-review.
- Clients see the value only on an approved profile. Credential documents and internal review metadata keep their current access rules.
- Older profiles and callers can omit the field. Omitting the field preserves a saved value.

## Data

- **Stored:** One optional number deliberately submitted for publication alongside the existing profile.
- **Encrypted:** The number is public profile data following approval. Credential files retain their existing encryption.
- **Consent:** The optional field is labelled as public after review. Saving submits it through the existing profile flow.
- **Retention:** Clearing the field or deleting the profile removes the value.
- **Access:** The therapist and internal reviewer can see the proposal. Clients can only see the approved profile value.
- **Sent outside:** Nothing.
