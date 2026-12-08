---
id: SPEC-0174
title: Present live appointment checkout with explicit launch configuration
status: draft
goal: 1
data: identifying
---

# Present live appointment checkout with explicit launch configuration

Supports capability 2.

## Acceptance criteria

- In a configured launch environment, the client sees the price before explicitly
  confirming a paid appointment checkout. Only the intended ZarinPal host can open.
- An OK gateway return checks the saved checkout under the owner's session. An
  unsuccessful return leaves the booking unchanged and offers a manual status check.
- The result, receipt and reconciliation views identify live and sandbox payments.
- The live mode fails to start with invalid merchant or callback configuration,
  pre-launch settings, or draft consent. Pausing new payments leaves existing
  live attempts verifiable with the same merchant.
- Staging keeps its existing modes. No deployment configuration or migration
  starts a live charge by default.

## Data

- **Stored:** No new persistent data.
- **Encrypted:** All stored gateway authorities and references use the existing
  account-bound encryption. The start page displays only the public booking fee.
- **Access:** Account-owned payment result and receipts. The existing admin queue
  sees the payment environment with limited reconciliation data.
- **Consent:** The buyer confirms the displayed price before the gateway opens.
  The gateway handles any decision to pay.
- **Retention:** Browser history restore reloads private checkout and receipt views.
- **Sent outside:** Only the bounded live gateway request described by SPEC-0172.
