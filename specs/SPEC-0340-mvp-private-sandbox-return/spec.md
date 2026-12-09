---
id: SPEC-0340
title: Use the private gateway return for sandbox appointments
status: draft
goal: 1
data: identifying
---

# Use the private gateway return for sandbox appointments

Sandbox appointment checkout uses the same parameter-stripping return path as
live appointment checkout. This lets testers verify the MVP booking journey
without sending the provider authority to the site root.

## Acceptance criteria

- A new sandbox appointment sends the provider the same-host browser return path and its opaque checkout ID.
- A successful return opens the app's checkout verification. Cancellation opens the existing cancelled view. The return does not make a payment or create a booking.
- The existing proxy rule omits raw requests for that path from access logs. The app removes the gateway authority before redirecting or logging the path.
- Pending callbacks to the old sandbox root still open the existing signed-in verification flow. Live checkout and other product callbacks keep their behavior.

## Data

- **Stored:** Nothing new. The existing checkout keeps its encrypted gateway authority.
- **Encrypted:** The browser return uses HTTPS. Existing checkout encryption is unchanged.
- **Consent:** The client chooses to enter the sandbox gateway before a return can occur.
- **Retention:** The raw gateway authority is discarded on the callback. The app retains the normalized routing ID and status in the same way as the existing endpoint.
- **Access:** The public relay can redirect only. Payment verification and references still need the authenticated checkout owner.
- **Sent outside:** The existing authority request gives the gateway the new same-host browser return path and opaque checkout ID. Nothing new is sent on the callback.
