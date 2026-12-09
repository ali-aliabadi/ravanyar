---
id: SPEC-0302
title: Collect anonymous feedback on a completed free lesson
status: draft
goal: 4
data: identifying
---

# Collect anonymous feedback on a completed free lesson

Supports audience feedback in capability 21. In the staging demo, a learner who
completed the current free lesson can submit one anonymous answer about usefulness.

## Acceptance criteria

- The current published lesson, an active access grant and completion of that
  edition are required. An expired or stale edition cannot accept a vote.
- The client reviews the disclosure and submits one deliberate answer. Afterward,
  the form shows receipt status. Repeated requests do not change or duplicate the vote.
- The tally contains only two encrypted counts for the edition. One keyed receipt
  per account and edition records the disclosure version and date.

## Data

- **Stored:** Edition-scoped encrypted totals, a keyed deduplication receipt, consent version and submission time.
- **Encrypted:** The counts use the application key and edition row binding. The receipt uses a keyed hash of the edition and account.
- **Consent:** The learner confirms one answer after being told that it joins an anonymous tally and cannot be withdrawn individually.
- **Retention:** The tally and deduplication receipts follow the edition. No individual answer is retained.
- **Access:** An eligible learner sees their receipt status. Reporting requires a separate editor workflow.
- **Sent outside:** Nothing.
