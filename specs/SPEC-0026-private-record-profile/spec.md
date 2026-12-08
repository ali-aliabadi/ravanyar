---
id: SPEC-0026
title: Keep self-reported information in the client's private record
status: draft
goal: 1
data: clinical
---

Clients can record personal care goals, relevant history, and medication notes they report
themselves. The private profile sits alongside confirmed session summaries. Each field is
optional and clearing the form removes the profile.

## Acceptance criteria

- [ ] The client can open, save, update and clear their own profile from the record.
- [ ] Therapists and other accounts cannot access the profile, including through the existing
  session summary and booking screens.
- [ ] Medication notes are labeled as self-reported. They do not produce recommendations.
- [ ] The profile is encrypted and its field values never appear in audit logs or errors.

## Data

- **Stored:** Optional self-reported goals, background and medication notes.
- **Encrypted:** The three fields live in one sealed client account field, bound to the account.
- **Consent:** Saving is an explicit private action. It does not grant anyone else access.
- **Retention:** Clearing the profile removes it. Account deletion removes the ciphertext and
  shreds the key.
- **Access:** Owner only, with non-cacheable responses and an access-log entry for actual reads.
- **Sent outside:** No third party or AI service receives any field.
