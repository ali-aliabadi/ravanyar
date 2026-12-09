---
id: SPEC-0251
title: Document assessment usage terms independently of reference review
status: draft
goal: 3
data: none
---

Catalog editors can record the usage scope they reviewed and cite the
public terms for the specific instrument edition. Approved clinicians
can see this record when choosing a reference.

## Acceptance criteria

- [ ] New and legacy references with no recorded scope show that status.
- [ ] A recorded scope needs a public HTTPS terms link.
- [ ] Editors can change or clear the terms. Older API clients that omit
  the field preserve the existing record.
- [ ] Reference review and use terms are separate. The entry does not
  change which instruments the app administers.
