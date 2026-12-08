---
id: SPEC-0146
title: Offer an alternative after a declined referral
status: draft
goal: 3
data: clinical
---

# Offer an alternative after a declined referral

Source: capability 19, Advanced Referral Network.

## Requirements

- After a specialist declines, the original sender can open the existing
  verified directory and propose a different specialist for the same appointment.
- The previous specialist is omitted. The server independently requires a
  declined referral owned by the sending therapist and a distinct recipient.
- Create a fresh pending proposal. The client reviews the new recipient and the
  exact proposed content, then chooses whether to share.
- The old referral retains its declined status and no access is reopened.
  Consent, opinions, and question text are not carried over. The sender may
  choose to write a new question.

## Data

- **Stored:** existing referral shape with the same appointment, the new
  proposed recipient, and a fresh snapshot from the confirmed note. There is
  no new durable cross-referral field.
- **Encrypted:** the snapshot and any newly written question use the client's
  key and the new referral's row-bound associated data.
- **Access:** only the sending therapist may start the alternative. The client
  reviews it. The new specialist has no access until the client approves.
- **Consent:** a new recipient requires a new versioned consent event. A
  declined referral gives no permission to disclose any data.
- **Retention:** the reference and snapshot retain the existing referral
  expiry, revocation, and account-erasure behavior.
- **Sent outside:** no external transfer. Approved disclosure follows the
  existing restricted in-app referral procedure.
