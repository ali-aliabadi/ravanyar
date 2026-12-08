---
id: SPEC-0128
title: Opt into internal review of an appointment technical report
status: draft
goal: 1
data: identifying
---

The reporter can choose to share a saved technical category with internal
support reviewers. An administrator can acknowledge it, and the reporter
can see the status and withdraw sharing.

## Acceptance criteria

- [ ] Existing reports remain private until the reporter explicitly shares
  them using the current notice version.
- [ ] The administrator sees only an opaque report ID, category and shared time.
- [ ] Anyone else is denied. Withdrawing or changing the category makes the old
  disclosure unavailable. Retrying an unchanged save keeps current consent.
- [ ] The reporter sees acknowledgment. Recording it makes no changes to the
  appointment and sends no external communications.

## Data

- **Stored:** Opaque share identifier, notice version and share and acknowledgment timestamps added to
  the existing technical report.
- **Encrypted:** The category remains sealed under the reporter's key.
- **Consent:** Sharing requires a separate explicit action for the notice version.
- **Retention:** Withdrawal removes the review grant immediately. Deleting the
  report or either participant's account removes its data.
- **Access:** Only the reporter and administrators reviewing an active grant read
  the category. Review reads are audited.
- **Sent outside:** Nothing.
