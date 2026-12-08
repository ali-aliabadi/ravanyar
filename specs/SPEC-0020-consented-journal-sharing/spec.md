---
id: SPEC-0020
title: Share one text journal entry with a booked therapist
status: draft
goal: 2
data: clinical
---

## Outcome

A client can share one selected text entry with the approved therapist from a finished
appointment, following an explicit confirmation naming the therapist. The therapist can open
the entry from shares received. The client can withdraw the share from the original entry.
This is for routine follow-up. No notification or response deadline is implied.

## Acceptance criteria

- [ ] An owner can share only a text entry they own, using the current consent version and
  their own finished appointment. Each entry has at most one active share.
- [ ] The chosen therapist sees the entry and the appointment that identifies its context.
  Other therapists and other clients cannot retrieve it.
- [ ] Withdraw immediately prevents future reads. Delete an entry or either account and
  access is removed. Revoking a grant does not remove copies a recipient has already made.
- [ ] Shares and recipients are private in both lists. A therapist read creates an audit row.

## Data

- **Stored:** Opaque entry and booking IDs, consent document version, consent and withdrawal times.
- **Encrypted:** The original text remains under the client's key. Sharing creates no second copy.
- **Consent:** One explicit, versioned confirmation for this entry and this therapist. The
  terms, journal save action and session consents grant no access by themselves.
- **Retention:** Removing the entry or either account removes the grant. An inactive receipt
  remains until that deletion so its withdrawal time can be retained.
- **Access:** The client sees their own grant. An approved recipient can read while their
  specific grant is valid and both accounts are active. Reads are logged by actor and client IDs.
- **Sent outside:** No network call, LLM or notification makes use of the entry.
