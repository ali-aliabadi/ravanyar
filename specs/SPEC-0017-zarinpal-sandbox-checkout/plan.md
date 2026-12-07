---
id: SPEC-0017
---

## Approach

Serialize checkout creation and booking writes on the slot row. Make ZarinPal calls outside
transactions and finalize only after provider verification. Keep the sandbox host fixed and
validate the callback origin at startup. The callback brings the user back to the web client,
which asks an authenticated endpoint to verify the saved authority. The app never trusts the
browser's amount, payment result or provider authority.

## Provider reference

[ZarinPal's official SDK](https://github.com/ZarinPal/ZarinPal-node-SDK) and
[ZarinPal's checkout implementation](https://github.com/ZarinPal/Zarinpal-Python-Sdk).

## Risks

An unpaid checkout can be abandoned. Its hold expires automatically. A gateway-verified payment
can arrive after the hold expires. Save its reference and show review status without booking it.
