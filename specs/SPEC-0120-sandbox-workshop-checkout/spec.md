---
id: SPEC-0120
title: Reserve priced workshop seats through sandbox checkout
status: draft
goal: 4
data: identifying
---

Clients can try priced registration on a configured pre-launch host. A client
accepts the current participation rules and holds a seat for at most ten
minutes. Verified sandbox payment turns it into the same private reservation
used for workshop attendance, instructions and reminders.

## Acceptance criteria

- [ ] Checkout requires the current publication, exact price in rials and
  current participation rules. The server controls the submitted amount.
- [ ] Pending holds, successful reservations and simultaneous requests honor
  one capacity limit. A retry can resume the same live hold.
- [ ] Only a successful provider verification for the purchaser can confirm
  a seat. Late or withdrawn verifications retain a private review receipt.
- [ ] Expiration releases capacity. The same checkout cannot create another seat.
- [ ] Only buyers see their receipts. The gateway gets the amount, a generic
  label and an opaque return identifier.
- [ ] Real-money checkout is unavailable. Free booking still works.

## Data

- **Stored:** Opaque buyer and workshop relations, publication and timing,
  participation version and state.
- **Encrypted:** The price and provider references are sealed with the buyer's
  key and row-bound authenticated encryption.
- **Consent:** The buyer explicitly accepts the current workshop rules and
  proceeds to the sandbox. No attendance or record-sharing consent is implied.
- **Retention:** Buyer erasure deletes the attempts. Organizer erasure detaches
  a removed workshop from any retained buyer receipt.
- **Access:** Only the signed-in purchaser reads or verifies an attempt.
  Organizers see no individual checkout or receipt data.
- **Sent outside:** Amount, fixed generic description and random callback
  identifier to the configured ZarinPal sandbox. No workshop or client details.
