---
id: SPEC-0309
title: Let both participants privately report an appointment that did not take place
status: draft
goal: 1
data: identifying
---

# Let both participants privately report an appointment that did not take place

Supports the missed-appointment and support requirements in MVP capability 2.
The existing private issue form offers a neutral option after the scheduled end.

## Acceptance criteria

- Either participant can select the missed-appointment category after the
  scheduled end and within the existing report window.
- A reporter can save it privately and separately share the category and time
  with an internal reviewer. Other participants retain their existing access.
- The report records what the participant selected. Attendance, payment and
  rating follow their separate workflows.

## Data

- **Stored:** One additional fixed choice in the existing encrypted category.
- **Encrypted:** The category retains the reporter's key and the per-row binding.
- **Consent:** Internal review uses the existing explicit sharing step.
- **Retention:** The existing report and account deletion behavior applies.
- **Access:** The reporter and authorized internal reviewer under the existing consent rules.
- **Sent outside:** Nothing.
