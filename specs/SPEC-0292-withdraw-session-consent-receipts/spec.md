---
id: SPEC-0292
title: Withdraw summary consent from an appointment receipt
status: draft
goal: 1
data: clinical
---

# Withdraw summary consent from an appointment receipt

Supports capabilities 1 and 23. A participant who has an unwithdrawn summary
consent receipt can revoke it from the appointment's receipt screen even after
the call closes. The screen displays the resulting withdrawal time.

## Acceptance criteria

- The action uses the existing booking withdrawal endpoint. It is available to
  the participant for their own unwithdrawn grants and asks for confirmation.
- Withdrawal stops any further processing under that consent and clears the
  unconfirmed draft using the existing rules. A reviewed, confirmed summary
  remains in the record, and the other participant's receipt stays private.
- After successful withdrawal the receipt refreshes and shows the timestamp.
  An appointment with no grant or only withdrawn grants offers no action.

## Data

- **Stored:** existing withdrawal timestamp only. No new clinical record is created.
- **Encrypted:** clinical contents keep the existing note encryption and retention.
- **Access:** the booking participant can withdraw only their own grants.
- **Consent:** the receipt records an explicit withdrawal. It grants no permission.
- **Retention:** the existing booking ledger and draft cleanup rules apply.
- **Sent outside:** none.
