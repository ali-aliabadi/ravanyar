---
id: SPEC-0006
---

## Approach

Add one pre-launch-only setting, exposed by the health endpoint for the frontend.
Require a server-side secret header on both login endpoints in mock mode. The trusted
staging gateway injects it after authenticating testers. The browser never receives it.
Use the sign-in challenge and session hashing in `core.services` with a separate mock
namespace. Skip outgoing reminders in mock mode. Show a test checkout during new bookings
and call the existing booking endpoint only after the tester completes the checkout.

## Alternatives rejected

A gateway sandbox would require an external account and callback. A payment table would
store a transaction which never happened.

## Risks

The test code is predictable by design. Enable the setting only after verifying private
access to the staging deployment, including its origin. Keep the staging database separate
from real user data. Keep mock credentials out of the privileged sign-in path.
