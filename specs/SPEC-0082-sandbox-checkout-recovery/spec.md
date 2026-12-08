---
id: SPEC-0082
title: Find an unfinished sandbox checkout after leaving the gateway
status: draft
goal: 1
data: identifying
---

A client can find a previously started ZarinPal sandbox checkout from the bookings
screen and ask the existing verification flow to check its result again.

## Acceptance criteria

- [ ] The list shows only the signed-in client's pending checkouts with an issued authority.
- [ ] Expired holds are listed for verification of late payment. They cannot be booked.
- [ ] Verification uses the existing checkout identity. Opening the list does not call the provider or start a charge.
- [ ] Confirmed receipts and operator review keep their existing flow.
- [ ] The list omits authorities, references, appointment details and contact fields.

## Data

- **Stored:** No new data. Reads existing checkout UUIDs, amounts and timestamps.
- **Encrypted:** Existing encrypted authority and reference remain protected and are absent from the list.
- **Consent:** The client starts the sandbox checkout and explicitly opens verification.
- **Retention:** Unchanged from sandbox checkout and account erasure rules.
- **Access:** The owning, signed-in client only. The list is not cached.
- **Sent outside:** Listing sends nothing to the provider. The existing verification endpoint uses the stored sandbox payment fields.
