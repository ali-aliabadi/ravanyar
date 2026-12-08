---
id: SPEC-0104
title: Acknowledge a client-shared session rating
status: draft
goal: 3
data: identifying
---

An approved therapist can acknowledge the rating that a client chose to share.
The client sees the acknowledgment on the share page.

## Acceptance criteria

- [ ] The assigned therapist can acknowledge the current active share once.
- [ ] A stale page cannot acknowledge a withdrawn or replaced grant.
- [ ] Acknowledgment clears when sharing ends or the client changes their rating.
- [ ] The client's original rating stays private on withdrawal.

## Data

- **Stored:** The acknowledgment time on the currently shared rating.
- **Encrypted:** The existing scores remain sealed with the client's data key.
- **Consent:** The client chooses to share. The therapist explicitly acknowledges receipt.
- **Retention:** Until withdrawal, score change, or account or rating deletion.
- **Access:** Only the client and the treating therapist during the active share.
- **Sent outside:** Nothing.
