---
id: SPEC-0226
title: Reply privately to feedback shared after a session
status: draft
goal: 3
data: clinical
---

A therapist can reply to a client who chose to share ratings for a finished
session. The reply appears on the client's existing feedback sharing screen.

## Acceptance criteria

- [ ] Only the approved treating therapist can publish, replace, or remove
  a reply while the client shares their feedback.
- [ ] The reply is tied to the exact share. Revocation, rating changes, and
  feedback deletion remove it. A new share begins without a reply.
- [ ] A reply acknowledges receipt and is visible only to that feedback's
  client and approved treating therapist.
- [ ] The text is plain text, bounded, and excluded from notifications and
  public ratings.

## Data

- **Stored:** An optional therapist response, attached to existing session feedback.
- **Encrypted:** The reply uses the client's data key and reply-specific row associated data.
- **Access:** The client and the identified, currently authorized therapist. Reads use the existing audited feedback grants.
- **Consent:** The client explicitly shares or withdraws the rating. The therapist explicitly publishes each response to that client.
- **Sent outside:** None.
- **Retention:** Clear the response when the client changes, withdraws, or deletes feedback, when the therapist removes it, or with owner account deletion.
