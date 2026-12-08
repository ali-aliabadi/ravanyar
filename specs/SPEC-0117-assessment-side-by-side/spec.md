---
id: SPEC-0117
title: Review two confirmed assessments from the same instrument edition
status: draft
goal: 3
data: clinical
---

A client can review two earlier clinician-confirmed results together in their
private record when both have the same recorded instrument and edition.
The view displays the original dates and clinician text in chronological order.

## Acceptance criteria

- [ ] Only confirmed results visible in the client's record can be selected.
- [ ] Selections can span pages and must have a matching known instrument edition.
- [ ] The combined view preserves the dates and original clinician text.
- [ ] Leaving the screen clears the selections.

## Data

- **Stored:** Nothing new. The two selections live in the open page.
- **Encrypted:** The existing confirmed results remain sealed.
- **Consent:** The client deliberately selects the results for review.
- **Retention:** The combined view exists only on the current page.
- **Access:** The authenticated owner reads the existing results through the
  current audited access policy.
- **Sent outside:** Nothing.
