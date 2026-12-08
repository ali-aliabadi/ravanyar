---
id: SPEC-0043
title: Restrict the Gemini note-taking adapter to pre-launch test accounts
status: draft
goal: 1
data: clinical
---

Keep the existing Gemini integration available for synthetic development checks only.
Outside pre-launch, or when either appointment participant is outside the test allowlist,
the assistant does not join the call or send data to Gemini. Therapists can still write
manual summaries.

## Acceptance criteria

- [ ] A configured provider key alone never enables Gemini on a clinical deployment.
- [ ] Both participants must use allowlisted test accounts and consent before a pre-launch call is eligible.
- [ ] The provider wrapper rejects calls outside pre-launch before making any HTTP request.
- [ ] Operator instructions distinguish the existing synthetic integration from clinical use.

## Data

- **Stored:** No new data. The existing versioned recording and summary consent records remain in place.
- **Encrypted:** The existing note and audio protections remain in effect. The test allowlist match uses existing keyed phone indexes.
- **Consent:** Both test participants must agree separately to each session. This consent does not enable Gemini for real client data.
- **Retention:** No changes to transcript or note retention.
- **Access:** The worker requires a pre-launch environment and two allowlisted identities, checked before accessing any call audio.
- **Sent outside:** Only authorized synthetic test audio and text can reach Gemini under the existing development flow.
