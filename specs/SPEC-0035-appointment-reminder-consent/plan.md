---
id: SPEC-0035
---

Use the existing versioned consent ledger and account consent controls. Select only due
bookings with the current reminder grant. Before delivery, lock the client and the booking,
then recheck consent and booking status. This serializes the send with withdrawal and
prevents concurrent workers from sending the same successfully recorded reminder.
