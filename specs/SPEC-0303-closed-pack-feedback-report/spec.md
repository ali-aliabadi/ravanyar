---
id: SPEC-0303
title: Summarize anonymous feedback after a free edition closes
status: draft
goal: 4
data: identifying
---

# Summarize anonymous feedback after a free edition closes

Supports the audience feedback requirement in capability 21. The staging
editor can see a coarse usefulness result in a free lesson's edition history.

## Acceptance criteria

- The active edition displays a collecting status. The editor can request a
  summary after the edition closes.
- A report requires at least five responses in each answer group. Qualifying
  editions display a fixed band based on whether an answer reached 60 percent.
- The report returns a single status or band. Clients and specialist reviewers
  retain their existing access to their own workflows.

## Data

- **Stored:** No additional data. The report uses the existing anonymous tally for that edition.
- **Encrypted:** The server opens the edition-bound encrypted tally only after the edition closes.
- **Consent:** Contributions use the explicit anonymous feedback notice.
- **Retention:** Existing edition retention applies.
- **Access:** Staging editors see the band through a no-store request.
- **Sent outside:** Nothing.
