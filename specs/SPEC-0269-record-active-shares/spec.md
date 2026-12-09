---
id: SPEC-0269
title: Review current journal and referral permissions from the client record
status: draft
goal: 1
data: clinical
---

# Review current journal and referral permissions from the client record

Supports MVP capability 3. The client can open a single list of journal shares and specialist
referrals that currently grant access. The list offers journal withdrawal and links to the
existing per-referral controls.

## Acceptance criteria

- The owner sees only currently usable journal and referral grants, with recipient, grant
  type, share date and expiry when available. Drafts, expired and revoked shares are excluded.
- The list is paginated, non-cacheable and limited to metadata. It does not load journal
  bodies, referral content or any account's underlying clinical record.
- Journal withdrawal uses the existing owner-only operation after confirmation and preserves
  the private original. Referral management keeps the existing consent boundaries.

## Data

- **Stored:** No new records beyond the existing owner-read access log.
- **Encrypted:** Existing encrypted journal entries, referral summaries, questions and other
  clinical content are neither read nor written by this list.
- **Consent:** Clients see their own prior disclosure decisions. Viewing the list grants
  nothing. Withdrawal is explicit.
- **Retention:** Grant history, expiry and account erasure use the existing policy.
- **Access:** Only the client can open their own list. The service reuses recipient eligibility
  checks and the private record timeline access audit.
- **Sent outside:** Nothing.
