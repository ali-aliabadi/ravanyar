---
id: SPEC-0094
title: Let the client share a written opinion with the referring therapist
status: draft
goal: 3
data: clinical
---

A client who has received a written second opinion can explicitly share that fixed
response with their named referring therapist for the remainder of the active request.

## Acceptance criteria

- [ ] Publishing to the client grants no access to the referring therapist.
- [ ] Only the client can approve or withdraw the separate sharing consent.
- [ ] The named, verified referring therapist can open only the shared written response, with an access audit.
- [ ] Withdrawing sharing leaves the client's private copy available. Removing the response or closing the referral also removes sharing.
- [ ] No other therapist, administrator or recipient can use the sharing permission.

## Data

- **Stored:** A separate consent version and time on the existing referral. The encrypted response is not duplicated.
- **Encrypted:** The shared view decrypts the existing ciphertext under the client's key and the written-opinion row binding.
- **Consent:** The client reviews the response, sees the named referring therapist and grants a versioned read permission for that request.
- **Retention:** The grant ends on withdrawal, response removal, referral closure, expiration or account erasure.
- **Access:** Only the owner and the named, approved referring therapist while a current grant exists. Each clinical read is audited.
- **Sent outside:** Nothing.
