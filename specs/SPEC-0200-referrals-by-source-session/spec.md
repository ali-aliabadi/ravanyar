---
id: SPEC-0200
title: Group coordinated referrals by their source session
status: draft
goal: 3
data: clinical
---

# Group coordinated referrals by their source session

Supports capabilities 17 and 19. The client and the originating clinician can
review the separate specialist referrals linked to one session together.

## Acceptance criteria

- From a referral, the client or originating approved therapist can open a
  paginated list of referrals from the same session and see each status.
- A recipient, unrelated client or another clinician cannot open this list,
  even with an active share for one of the listed referrals.
- Each item opens its existing detail and consent flow. The list provides
  no shared case record or expanded access to notes and opinions.

## Data

- **Stored:** No new fields. The group uses the existing source session ID.
- **Encrypted:** Referral summaries, questions and replies stay in existing
  owner-key storage. The list service reads metadata only.
- **Access:** The appointment owner and its originating approved therapist.
- **Consent:** Existing per-recipient consent and withdrawal apply to every item.
- **Retention:** Existing referral history and erasure apply.
- **Sent outside:** Nothing.
