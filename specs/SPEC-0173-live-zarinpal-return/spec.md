---
id: SPEC-0173
title: Route ZarinPal browser returns without retaining gateway parameters
status: draft
goal: 1
data: identifying
---

# Route ZarinPal browser returns without retaining gateway parameters

Supports capability 2. The return URL relays an opaque appointment checkout ID
to the app using a same-origin fragment, matching the [ZarinPal return
contract](https://www.zarinpal.com/docs/paymentGateway/connectToGateway).

## Acceptance criteria

- A valid browser return with provider status OK opens the signed-in checkout
  verification view. Other provider statuses lead to the closed return view.
- The browser return cannot create a booking, call the gateway, supply an authority
  for verification, or bypass the checkout owner's session.
- Only a valid opaque UUID and the fixed OK or NOK status survive parameter parsing.
  The proxy and application do not log the raw authority or other return parameters.
- Responses contain no cacheable body or link to an external site. An incomplete
  result goes to the appointments screen.

## Data

- **Stored:** No new storage. The existing authenticated checkout retains its own
  encrypted authority.
- **Encrypted:** The callback uses HTTPS. The app discards any provider authority
  attached to the browser return before logging or responding.
- **Access:** The browser must be able to follow the return without a session.
  Reading, verifying or changing the underlying checkout still requires its owner.
- **Consent:** The user chooses to enter the provider checkout in the preceding flow.
- **Retention:** No request parameters from the callback except its normalized opaque
  routing ID and status can reach application access logging.
- **Sent outside:** No subsequent network call occurs on the browser return.
