---
id: SPEC-0069
title: Request a non-urgent second opinion with specific client consent
status: draft
goal: 3
data: clinical
---

The therapist on a completed appointment can add a second-opinion question to a proposed
referral. The client sees the fixed question and confirmed session summary and chooses
whether to share both with the named specialist. The existing recipient reply remains
available for accepting or declining the consultation.

## Acceptance criteria

- [ ] The question is encrypted separately and the recipient sees neither item before consent.
- [ ] The client previews the question, summary and named specialist before approving the second-opinion consent version.
- [ ] Routine referral approval grants no access to a second-opinion question.
- [ ] Declining, expiration or withdrawal clears the question and closes recipient access.
- [ ] The request is for non-urgent professional input and does not decide the client's diagnosis or emergency routing.

## Data

- **Stored:** An encrypted question on the existing referral, with a separate consent version when approved.
- **Encrypted:** The client's data key and the referral UUID as associated data, using a distinct field binding.
- **Consent:** Separate, versioned approval for the named specialist to read the fixed question and summary.
- **Retention:** At most the existing referral window, with erasure on decline, withdrawal, expiration or account erasure.
- **Access:** The client and the consenting, named recipient. Decryption uses the existing audited referral grant.
- **Sent outside:** Nothing.
