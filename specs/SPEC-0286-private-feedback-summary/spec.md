---
id: SPEC-0286
title: Preview a therapist's private aggregate experience feedback
status: draft
goal: 3
data: clinical
---

# Preview a therapist's private aggregate experience feedback

Supports capability 18. An approved, allowlisted staging therapist can request
an aggregate of overall experience ratings that synthetic clients have already
chosen to share with that therapist. The preview remains in the feedback inbox.

## Acceptance criteria

- The summary uses the latest currently shared overall rating per allowlisted
  client from a finished booking in the last ninety days. It appears only after
  at least five distinct clients qualify.
- Display the number of contributors, one rounded mean out of five and how it is
  calculated. Explain that it measures reported experience. There are no names,
  comments, bookings or clinical outcomes in the summary.
- Withdrawal, cancellation or editing a shared rating removes it from the preview.
  No public profile, employer, advertiser or other therapist can read it.
- The demo is unavailable outside the existing pre-launch allowlist.

## Data

- **Stored:** no new data or computed result. Inputs are existing shared ratings.
- **Encrypted:** the rated experience stays in its existing sealed storage.
- **Access:** the approved therapist who already receives the named shares can see
  the aggregate in staging. Each decrypted score uses the existing access log.
- **Consent:** only current, explicit therapist-specific shares are included.
- **Retention:** aggregation is computed on demand; withdrawal and account erasure
  take effect through the existing authorization rules.
- **Sent outside:** none.
