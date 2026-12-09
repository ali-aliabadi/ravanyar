---
id: SPEC-0284
title: Let a journal owner set a time limit on sharing
status: draft
goal: 2
data: clinical
---

# Let a journal owner set a time limit on sharing

Supports capabilities 3 and 16. When sharing one text entry with a verified
therapist from a finished appointment, a client can choose how long the therapist
can open it. The app shows the selected duration in the confirmation and the
recorded expiry beside the active permission. The user can still withdraw sooner.

## Acceptance criteria

- The browser offers one, seven or thirty days or access until withdrawn. The API
  accepts whole days from one through thirty, or no expiry for existing callers.
- At expiry the grant disappears from both lists and every new content read is
  denied. The underlying entry stays in the owner's journal. Sharing it again
  creates a fresh grant with a new confirmation. Retries for an active grant keep
  its original expiry.
- The client sees expiry in the journal and active record permissions. The recipient
  sees expiry in their privately received list. The version of the sharing consent
  and the existing role, appointment, authorization and audit rules still apply.

## Data

- **Stored:** one optional expiration timestamp in the existing grant row.
- **Encrypted:** the note remains under the owner's key. No content is copied.
- **Access:** the booked therapist can read only while the current grant is valid.
  The existing audit records apply to content reads.
- **Consent:** the confirmation names the chosen therapist and the duration, which
  are bound to the grant. Existing indefinite grants remain revocable.
- **Retention:** the original timestamps remain until the entry or either account
  is deleted. Renewing after expiration closes the previous grant at expiry.
- **Sent outside:** none.
