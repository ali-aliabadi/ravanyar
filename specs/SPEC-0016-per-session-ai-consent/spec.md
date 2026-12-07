---
id: SPEC-0016
title: Ask for AI summary consent for each booked session
status: draft
goal: 1
data: clinical
---

## Problem

The account-level AI preference can currently enable transcription for a later booking without
both participants making a choice for that session.

## Outcome

The account preference enables access to the option. Each participant separately agrees to the
current disclosure for the specific booking before the assistant can join or send speech or
text to Gemini. The call remains available without AI summaries. Either participant can stop
AI processing for the rest of that booking, including during the call.

## Acceptance criteria

- [ ] The account preference alone, one booking confirmation, and an obsolete version do not
  authorize the assistant. Opening or joining the call does not itself grant consent.
- [ ] Both booking participants may grant the current version. Other users cannot inspect or
  change the booking's choices.
- [ ] Withdrawal clears that booking's unconfirmed notes and prevents new Gemini requests.
  Turning the account preference off also withdraws the account's available booking grants.
- [ ] The UI offers this choice before and during a call. Device checks and joining still work
  when the AI option is unavailable or declined.

## Data

- **Stored:** Opaque booking and account IDs, document version and grant and withdrawal times. Existing session content remains subject to SPEC-0005.
- **Encrypted:** No speech or notes are stored in the consent ledger. Existing session content is encrypted under the client's key.
- **Consent:** A current account opt-in and current booking grant from both parties. A participant's withdrawal closes the option for that booking. Calls are independent of both choices.
- **Retention:** Consent records remain linked to the booking until either account is deleted. Unconfirmed note content is removed on withdrawal.
- **Access:** Only the two booked participants enter the session. Each participant can read their own consent state. The worker checks both states without disclosing either person's decision to the other.
- **Sent outside:** Only the speech and text described in SPEC-0005, while both the account and booking consent are current for both people. An already-started request may finish after withdrawal, and its result is discarded.
