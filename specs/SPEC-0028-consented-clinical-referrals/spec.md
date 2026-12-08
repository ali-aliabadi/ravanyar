---
id: SPEC-0028
title: Refer a confirmed session summary with client approval
status: draft
goal: 1
data: clinical
---

An approved therapist can propose sending a confirmed session summary from their own finished
appointment to another approved therapist. The client can review the exact summary and
recipient, approve it, or decline. The chosen therapist can see the summary for 14 days
after approval, unless the client withdraws it sooner.

## Acceptance criteria

- [ ] The proposing therapist can select another approved therapist from the directory and
  submit a routine referral linked to a confirmed summary.
- [ ] The client can preview an immutable copy first. Approval names the recipient, version,
  scope and duration. The recipient has zero access while approval is pending.
- [ ] The recipient can read only their unexpired, approved referral. Later note edits are
  excluded. Withdrawal, expiry, account deletion or loss of recipient approval disables access.
- [ ] Clinical reads produce an audit entry. The recipient receives no phone, profile,
  transcript or unrelated record.

## Data

- **Stored:** A referral's booking link, proposed recipient, state, version, creation, approval,
  expiry and closure times, and one encrypted confirmed-summary snapshot.
- **Encrypted:** The snapshot is under the client's key and bound to the referral.
- **Consent:** Current referral document version, one recipient and one exact snapshot per
  approval. The client can decline or withdraw from the referral screen.
- **Retention:** The proposal expires after 14 days. Approval starts a new 14-day access period.
  Decline, withdrawal and scheduled expiry erase the snapshot. Deleting any party removes the
  referral. Receipts remain without content until account deletion.
- **Access:** The client can preview the snapshot and the approved recipient can open it after
  consent. The proposing therapist sees status and the name of the chosen therapist.
- **Sent outside:** No email, SMS, external system, or AI service receives the referral or snapshot.
