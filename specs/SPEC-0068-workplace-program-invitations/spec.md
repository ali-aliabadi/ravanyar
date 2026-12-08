---
id: SPEC-0068
title: Open a workplace learning program by private invitation
status: draft
goal: 5
data: none
---

An administrator can prepare an educational workplace program overview and issue a
code for invited staff. A signed-in client can use the code to open the overview and
continue to Ravanyar's educational workshops or private therapist booking.

## Acceptance criteria

- [ ] Administrators can create an overview and receive a unique, randomly generated code.
- [ ] Only a keyed index is stored. The original code is shown once at creation.
- [ ] An administrator can retire a code. Retired and invalid codes cannot open an overview.
- [ ] The code travels in a request body and redemption creates no account association or participation history.
- [ ] The program has no employer access to accounts, sessions or records.
