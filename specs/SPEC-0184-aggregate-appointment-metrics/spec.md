---
id: SPEC-0184
title: Report aggregate appointment operations metrics
status: draft
goal: 1
data: identifying
---

# Report aggregate appointment operations metrics

Implements the appointment portion of the shared product measurement requirement.
Ravanyar administrators see one platform-level report for the last completed
Gregorian month in Tehran time.

## Acceptance criteria

- The report counts booked and cancelled appointments whose scheduled start falls
  within the reporting month. A moved booking contributes through its replacement.
- Show the total only when the reporting population includes at least five distinct
  clients. Show the cancellation percentage or attendance-record coverage only
  when both sides of the relevant measure include at least five distinct clients.
- Attendance-record coverage measures the presence of an attendance entry among
  appointments that were booked and not cancelled. Attendance outcomes stay encrypted.
- The admin receives only the reporting dates and the values that pass the
  aggregation thresholds. The report covers the whole platform.

## Data

- **Stored:** No new records. The database derives counts from existing scheduling
  state, opaque account IDs, and the presence of attendance entries.
- **Encrypted:** This query does not read the contents of attendance or clinical records.
- **Access:** Active Ravanyar administrators. Distinct-client thresholds apply before
  any values leave the service. There are no adjustable cohorts or dates.
- **Consent:** The report uses aggregate operational metadata from the existing
  booking service. It performs no clinical content access or third-party sharing.
- **Retention:** Values are calculated on demand and not stored.
- **Sent outside:** Nothing.
