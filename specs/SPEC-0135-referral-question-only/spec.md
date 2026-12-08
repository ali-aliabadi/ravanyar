---
id: SPEC-0135
title: Let clients share only a second-opinion question
status: draft
goal: 3
data: clinical
---

The client can approve the consultation question alone, or the question and
confirmed summary together. The receiving clinician can still respond to a
question-only referral under the existing separate written-opinion consent.

## Acceptance criteria

- [ ] A proposed second opinion offers both scopes with distinct notice versions.
- [ ] Question-only approval removes the referral copy of the summary. The
  underlying session record remains in the client's private record.
- [ ] Retries cannot change an approved scope. Ordinary referrals continue
  using their existing notice and summary behavior.
- [ ] The usual expiry, recipient approval, withdrawal and written-opinion
  consent rules apply to both second-opinion scopes.

## Data

- **Stored:** The selected version and its existing consent time and expiry.
- **Encrypted:** The question and any retained summary use existing client-key
  field and row bindings.
- **Consent:** The client explicitly selects the scope before confirming.
  Written replies and onward disclosure remain separately consented.
- **Retention:** Approval of the narrow scope removes the referral copy of
  the summary. Withdrawal and expiry use the existing data removal flow.
- **Access:** Only the original client and approved named recipient can read
  the shared question. Reads remain audited.
- **Sent outside:** Nothing.
