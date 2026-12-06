---
id: SPEC-0006
title: Simulate sign-in and checkout on staging
status: draft
goal: 1
data: identifying
---

## Problem

Testing a booking from sign-in onward requires a configured test number, and the current
booking screen has no checkout step for testers to try.

## Outcome

On access-restricted staging, testers use any valid Iranian mobile-format test number and
enter its last six digits. Selecting a new appointment opens a clearly labelled Persian mock
checkout. Completing it books the appointment without moving money.

## Scope

- The optional mock mode requires a pre-launch deployment with invented data and private access.
- Ordinary sign-in uses the existing challenge, expiry and attempt limits without sending SMS.
  The allowlisted staging admin option still requires its configured operator code.
- Mock checkout presents the session and its display amount, with a way to complete it or go back.
  It asks for no card details and creates no payment record. Existing moves use the booking flow.
- Real payment processing and gateway integrations are out of scope.

## Acceptance criteria

- [ ] Mock mode is off by default. Startup requires pre-launch and a gate key. Both sign-in
  endpoints reject mock requests missing the trusted gateway key.
- [ ] A valid test number with no allowlist entry can request a code and sign in with its last
  six digits. A wrong code fails and requesting a code sends no SMS.
- [ ] The derived code cannot create or authenticate a privileged account, and issued mock
  challenges and sessions are unusable when mock mode is off.
- [ ] Reminders in mock mode do not contact the SMS provider.
- [ ] New bookings show the mock checkout only in mock mode. Going back makes no booking.
  Confirming books the selected slot once through the existing booking API and shows success.

## Data

- **Stored:** Existing sign-in challenges, invented account and appointment records. Checkout has no new columns or payment records.
- **Encrypted:** The existing per-account phone ciphertext, phone blind index and keyed challenge hash remain in use.
- **Consent:** The existing terms and privacy versions still gate account creation and booking. Mock checkout adds no consent or data use.
- **Retention:** Existing challenge, session and account deletion rules apply. Checkout keeps no separate record.
- **Access:** Team access gates staging. Existing account, booking and admin role checks apply inside the app.
- **Sent outside:** Mock sign-in, reminders and checkout send nothing to SMS or payment providers.
