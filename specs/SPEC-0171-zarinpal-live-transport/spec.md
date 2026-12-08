---
id: SPEC-0171
title: Prepare a separate live ZarinPal gateway transport
status: draft
goal: 1
data: identifying
---

# Prepare a separate live ZarinPal gateway transport

Supports capability 2. This is the provider transport for a later paid appointment
checkout. It follows the [ZarinPal gateway guide](https://www.zarinpal.com/docs/paymentGateway/connectToGateway)
and the [sandbox guide](https://www.zarinpal.com/docs/paymentGateway/sandBox).

## Acceptance criteria

- Live requests and redirects use the provider's fixed HTTPS live host.
  Sandbox calls continue to use the test host and their own credential.
- Authority tokens are checked against the expected format for their environment.
  To confirm a payment, the provider must return verification code 100 or 101
  and a valid transaction reference.
- Live transport refuses network requests on pre-launch and mocked deployments or
  when no live merchant is configured.
- The booking flow continues using the existing sandbox transport until the live
  checkout and launch configuration are wired in separately.

## Data

- **Stored:** No new storage.
- **Encrypted:** Checkout storage remains unchanged. TLS protects requests and redirects.
- **Access:** Server-side transport. Existing sandbox booking authorization remains in place.
- **Consent:** No live checkout user action is exposed by this change.
- **Retention:** No provider error body, card field, merchant value or authority is logged here.
- **Sent outside:** The live transport can send the same minimal gateway fields as
  sandbox once explicitly integrated. It sends no profile, card or clinical details.
