---
id: SPEC-0336
title: Filter the private care timeline by Tehran date range
status: draft
goal: 1
data: clinical
---

# Filter the private care timeline by Tehran date range

A client can narrow the timeline to recent care events while preserving event
types and access. This supports the longitudinal record in MVP capability 3.

## Acceptance criteria

- The client can show all dates or the last 7, 30 or 90 calendar days, including today in Tehran.
- The date range combines with the event type and applies before pagination.
- Initial confirmations, later corrections and referral lifecycle events use their existing event timestamps.
- Event detail links, owner scope, auditing and non-cacheable responses stay available.

## Data

- **Stored:** Nothing new. The chosen range is temporary.
- **Encrypted:** The query filters existing event timestamps. Clinical content is not decrypted for this list.
- **Consent:** The client chooses how to view their own record.
- **Retention:** No saved filter or additional care data.
- **Access:** The existing client-only timeline and audit scope apply.
- **Sent outside:** Nothing.
