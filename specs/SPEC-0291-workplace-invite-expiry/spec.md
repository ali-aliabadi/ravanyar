---
id: SPEC-0291
title: Limit a workplace invitation to its chosen access period
status: draft
goal: 5
data: none
---

# Limit a workplace invitation to its chosen access period

Supports capability 12. When issuing a workplace programme code, an editor can
choose the last date the code works. This sets the programme's invite period and
appears on the editor and programme screens in Tehran time.

## Acceptance criteria

- A code works through the end of the optional date in Tehran. After it expires,
  opening the programme, downloading its calendar and submitting responses fail.
- A programme with no end date keeps its current behavior. The editor can retire
  an invitation sooner or separately close an expired programme for aggregate
  reporting. The deadline does not reveal any individual participation.
- Existing booking and privacy controls remain independent. Downloaded calendar
  files stay under the recipient's control.
