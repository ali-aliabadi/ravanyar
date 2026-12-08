---
id: SPEC-0112
title: Summarize workplace feedback after a program closes
status: draft
goal: 5
data: identifying
---

Admins can read one coarse usefulness result for a closed workplace program.
Small groups or rare answers suppress the result. The report contains no
individual responses, percentages, or headcounts.

## Acceptance criteria

- [ ] Only admins can read a program report, and only after the invite is retired.
- [ ] A result requires at least five responses in each answer category.
- [ ] Eligible reports return one of three usefulness bands. The response exposes
  no counts or filters that could narrow the reporting group.
- [ ] Reading a result twice produces the same band because the tally is closed.

## Data

- **Stored:** Nothing new. The closed program contains the existing encrypted tally.
- **Encrypted:** Program-scoped keys protect raw totals.
- **Consent:** The learner separately confirmed contributing to the program's tally.
- **Retention:** Follows the closed tally. Individual submission receipts have already been deleted.
- **Access:** The organization's report is prepared by an authenticated admin. API output
  contains only the program-level band or its suppression status.
- **Sent outside:** Nothing.
