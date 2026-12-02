---
id: SPEC-0005
---

| # | Task | Test that proves it |
|---|------|---------------------|
| 1 | Join token for parties inside the window; therapist slots carry the booking id | `backend/src/core/tests/test_call_integration.py::test_parties_join_inside_the_window` |
| 2 | Outside the window is 409 | `backend/src/core/tests/test_call_integration.py::test_no_call_outside_window` |
| 3 | Strangers and other therapists 404; cancelled 409 | `backend/src/core/tests/test_call_integration.py::test_no_call_for_others_or_cancelled` |
| 4 | JWT verifies under the LiveKit secret; role and room only; the assistant cannot publish | `backend/src/core/tests/test_call_unit.py::test_livekit_token` |
| 5 | Cancel and move end the room (LiveKit call faked) | `backend/src/core/tests/test_call_integration.py::test_cancel_and_move_end_the_room` |
| 6 | `session_ai` is optional, versioned, and not required by routes | `backend/src/core/tests/test_notes_integration.py::test_session_ai_consent_is_optional` |
| 7 | Draft optional consent refused in production | `backend/src/core/tests/test_settings_unit.py::test_prod_refuses_draft_optional_consent` |
| 8 | The assistant joins only where both parties consented | `backend/src/core/tests/test_notes_integration.py::test_assistant_joins_only_with_both_consents` |
| 9 | Pieces go to Gemini with audio and a fixed instruction only; stored as ciphertext | `backend/src/core/tests/test_notes_integration.py::test_transcript_is_ciphertext_and_sent_without_identifiers` |
| 10 | Gemini request shape (URL, key header, inline audio) | `backend/src/core/tests/test_call_unit.py::test_transcribe_request` |
| 11 | Both speakers merge into one conversation on the session clock | `backend/src/core/tests/test_call_unit.py::test_lines_move_to_the_session_clock` and `test_notes_integration.py::test_draft_is_for_the_therapist_only` |
| 12 | Draft readable by the therapist only, logged | `backend/src/core/tests/test_notes_integration.py::test_draft_is_for_the_therapist_only` |
| 13 | Confirm shows the client the summary and deletes the transcript | `backend/src/core/tests/test_notes_integration.py::test_confirm_shares_summary_and_drops_transcript` |
| 14 | Withdrawal: unconfirmed data deleted, the assistant stops, nothing more sent | `backend/src/core/tests/test_notes_integration.py::test_withdrawal_drops_unconfirmed` |
| 15 | Unconfirmed notes expire after 14 days | `backend/src/core/tests/test_notes_integration.py::test_unconfirmed_notes_expire` |
| 16 | Other therapists and clients get 404 | `backend/src/core/tests/test_notes_integration.py::test_notes_are_private_to_the_pair` |
| 17 | Gemini errors retried, then marked in the transcript; no content logged | `backend/src/core/tests/test_notes_integration.py::test_failed_piece_is_retried_then_marked` |
| 18 | Account deletion removes notes | `backend/src/core/tests/test_notes_integration.py::test_deletion_removes_notes` |
| 19 | No token is 401 | `backend/src/core/tests/test_default_deny_unit.py::test_no_token_is_401_everywhere_but_public` |
| 20 | Audio at 16 kHz mono | `backend/src/core/tests/test_call_unit.py::test_wav_is_16khz_mono` |
| 21 | Deploy: LiveKit, assistant worker, nginx `/livekit/`, ports, launch gate, ADR 0007 | manual: the local stack, then a call between two networks on staging |
| 22 | Web: join, call screen, assistant sign, consent switch, therapist confirm, client summary | manual on the local stack in two browsers, with an invented role-played session |
