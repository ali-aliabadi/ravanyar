---
id: SPEC-0129
title: Show a private timeline of the client's care records
status: draft
goal: 1
data: clinical
---

Clients can scan when their session summaries, assessments, care goals and
therapist assignments were recorded. Each type links to the corresponding
part of the private record.

## Acceptance criteria

- [ ] The timeline sorts currently retained entries by their recorded time.
  It pages across dates and excludes notes that are still drafts.
- [ ] The list contains only dates, entry types and the client's own identifiers
  needed for navigation. Bodies are read through their existing scoped screens.
- [ ] The client can open a confirmed note directly. Assessment, goal and
  exercise entries open their corresponding sections.
- [ ] Other accounts and roles cannot inspect the client's timeline.

## Data

- **Stored:** No extra timeline record. Read existing entry metadata.
- **Encrypted:** All clinical bodies stay under their existing account keys.
- **Consent:** The client's existing right to view their own confirmed data applies.
- **Retention:** Entries removed from their source disappear from the timeline.
- **Access:** Client only. The timeline read is audited and sent with no-store.
- **Sent outside:** Nothing.
