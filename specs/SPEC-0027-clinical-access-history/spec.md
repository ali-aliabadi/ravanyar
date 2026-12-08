---
id: SPEC-0027
title: Show clients their therapist access history
status: draft
goal: 1
data: clinical
---

A client can open a history of permitted therapist reads of their session notes,
between-session exercises and explicitly shared journal entries. Each entry shows the access
time, type and the therapist's current public display name, if it is still published.

## Acceptance criteria

- [ ] Only the client whose information was read sees its activity.
- [ ] The list is paginated newest first and includes only successful therapist reads of the
  three specified data types. A client's own reads and denied attempts do not appear.
- [ ] The response contains the read time, type and optional public display name.

## Data

- **Stored:** No new fields. The existing append-only access log remains authoritative.
- **Encrypted:** The history reads opaque actor and client links. It never reads the original
  clinical content and only joins the therapist's public profile.
- **Consent:** The history reflects existing permitted reads and does not expand any access.
- **Retention:** Existing append-only retention applies. An account whose public profile
  is withdrawn is shown without its name.
- **Access:** The subject client only. Responses are non-cacheable.
- **Sent outside:** No access history is sent to a third party.
