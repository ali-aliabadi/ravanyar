---
id: SPEC-0262
title: Offer a private consultation entry point from workplace programmes
status: draft
goal: 5
data: none
---

# Offer a private consultation entry point from workplace programmes

Supports capability 12. A programme editor can optionally show invited participants a
confidential consultation entry point to Ravanyar's regular therapist directory.

## Acceptance criteria

- An editor can enable the entry point when issuing an invitation. Existing and new
  programmes retain the regular directory link by default.
- Only a client opening a valid programme invitation sees its consultation option.
  It explains that booking remains separate and that ordinary session terms apply.
- The directory link sends no programme code, identifier, title or participant marker.
  Navigation creates no report entry, booking attribution or participant record.

## Data

One configuration flag is stored with the programme. The existing private invitation and
booking boundaries remain in effect. No personal data is added or sent outside Ravanyar.
