---
id: SPEC-0304
title: Collect anonymous feedback on completed test purchases
status: draft
goal: 4
data: identifying
---

# Collect anonymous feedback on completed test purchases

Supports learning pack and studio capabilities 8 and 21. A staging learner can
give one anonymous usefulness answer after completing the lesson on their own
simulated purchase.

## Acceptance criteria

- Use the ordinary test purchase access and completion checks. The purchased
  edition must still be open for contributions, while archived study stays available.
- The learner sees the same optional feedback form and can confirm one response.
  A retry leaves the anonymous tally unchanged.
- The editor report includes closed paid editions using the existing response
  group minimum and decision bands.

## Data

- **Stored:** The existing edition tally and keyed consent receipt. Purchase identifiers stay inside the purchase workflow.
- **Encrypted:** Edition totals retain their existing ciphertext and associated data.
- **Consent:** The learner deliberately submits one answer after reading the anonymous tally notice.
- **Retention:** The receipt and aggregate follow the edition.
- **Access:** The eligible test buyer sees their receipt status. Editors see only the closed edition band.
- **Sent outside:** Nothing.
