---
id: SPEC-0350
title: Help participants recover when an online call cannot connect
status: draft
goal: 1
data: none
---

# Help participants recover when an online call cannot connect

When the call cannot connect after an authorized join, the waiting room shows
retry guidance. Appointment participants can open the existing issue form for
the same appointment. This supports connection recovery in MVP capability 2.

## Acceptance criteria

- A failed media connection leaves the waiting room in place, shows guidance,
  and preserves the device selections. Retrying requires another explicit join.
- Clients and therapists can open the existing report for their appointment.
  Showing the guidance does not save or send a report.
- Join-window and sign-in errors use their existing handling. Academic calls
  have retry guidance and retain their existing route and access rules.

## Data

- **Stored:** Nothing new. The issue form still requires explicit submission.
- **Encrypted:** No changes.
- **Consent:** Existing device and report controls apply.
- **Retention:** Guidance is cleared by retry or navigation.
- **Access:** The existing window, appointment, and report checks apply.
- **Sent outside:** No new destination or media delivery.
