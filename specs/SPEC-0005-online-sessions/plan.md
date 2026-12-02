---
id: SPEC-0005
---

## Approach

### 1. Joining a call: `core/calls.py`, `core/api_calls.py`

- **Window:** `OPENS = 10 min` before the start; `CLOSES = SESSION + 10 min` after it.
- **`join(account, booking_id)`:**
  - Loads the booking as its client, or as the slot's therapist; anyone else is
    `NotFoundError`.
  - A status other than `booked`, or a time outside the window, is `WrongStateError`.
  - Returns `{token, role, closes_at, assistant}`, where `assistant` says whether notes are on
    for this session. The browser connects to `/livekit` on its own origin.
- **`rooms.token(identity, room, expires)`:** a HS256 JWT built with `hmac`, `hashlib`,
  `base64` and `json`, so there is no JWT package.
  - Claims: `iss` (API key), `sub` (identity), `nbf`, `exp`, and `video: {room, roomJoin,
    canPublish, canSubscribe}`. The assistant cannot publish.
  - Identities are `client`, `therapist` and `assistant`. A rejoin with the same identity
    replaces the old connection.
  - The token carries no name: the screen labels the other side "مراجع" or "درمانگر". A
    first name in the token would reach the therapist outside the access log.
- **Ending rooms:** `booking._cancel` and `booking.move` call `rooms.end_room`, LiveKit's
  `DeleteRoom` (a Twirp POST with an admin token, via `urllib`, as `sms.py` does). It runs
  after the commit. A failure is logged by booking id only; the token expires at the window's
  end anyway.
- **Routes and lists:**
  - `GET /bookings/{id}/call` for both parties.
  - `TherapistSlotOut` gains `booking_id`.
  - The therapist's slot list keeps a slot until its call closes, so they can rejoin after the
    start.

### 2. Optional consent: `models/accounts.py`, `services.py`, settings

- `Document.SESSION_AI = "session_ai"`.
- Settings:
  - `CONSENT_VERSIONS` stays the set every route requires.
  - A new `OPTIONAL_CONSENTS = {"session_ai": "session-ai-draft-0"}`.
  - `grant_consent` accepts documents from both; `has_current_consent`, which every route
    checks, still reads only `CONSENT_VERSIONS`.
  - `prod.py` refuses a draft optional version outside pre-launch, as it does the required
    ones.
- `notes.consented(account)` is true for the current version, not withdrawn.
- **Withdrawing `session_ai`** calls `notes.drop_unconfirmed(account)`. That deletes the
  transcripts and drafts of the account's bookings that are still unconfirmed, and the worker
  sees the missing consent before its next piece and leaves.

### 3. Note model: `core/models/booking.py`

- **`SessionNote`:**
  - `booking`: OneToOne, primary key, PROTECT.
  - `transcript_ct`: an array of sealed pieces, so appending never decrypts what is there.
  - `summary_ct`: binary, nullable.
  - `status`: `listening`, `drafted` or `confirmed`.
  - `created_at`, `drafted_at` and `confirmed_at`.
- Both are sealed under the client's data key with
  `aad("core_sessionnote", <column>, booking_id)`.
- **Migration** `0007_session_notes`.
- **`Purpose.SESSION_NOTE`:** `authorize` allows a therapist to read a client's note only when
  the note's booking is on one of the therapist's slots. The service passes the booking, and
  the rule checks the pairing.

### 4. Notes service: `core/notes.py`

- **Worker side:**
  - `rooms_to_join()` returns the booked sessions whose call is open, with both consents and
    no summary yet. `start(booking_id)` creates the note.
  - `append(booking_id, text)` seals one piece of `[hh:mm:ss] speaker: text` lines and adds
    it.
  - `transcript_for_summary(booking_id)` reads it once to draft, logged as the client's own
    data used for them, as reminders do.
  - `draft(booking_id, summary)` sets the status to `drafted`.
- **Reading:** the transcript is every piece's lines, sorted. The time prefix puts both
  speakers into one conversation.
- **People side:**
  - `list_for_therapist(therapist)` (`GET /therapist/notes`) lists drafted and confirmed
    notes, with no content.
  - `for_therapist(therapist, booking_id)` returns the transcript and the summary, logged.
  - `confirm(therapist, booking_id, text)` stores the edited text as `confirmed`, deletes the
    transcript, and sets `confirmed_at`.
  - `for_client(client, booking_id)` returns the confirmed summary only.
- **Clean-up:**
  - `expire()` deletes the transcripts and drafts of notes 14 days past the session.
  - `drop_unconfirmed(account)` serves withdrawal.
  - `forget(account)` serves deletion.
  - `expire()` runs in the reminders loop.
- **Routes:**
  - `GET /bookings/{id}/note`: the therapist gets the draft and the transcript; the client
    gets the confirmed summary or 404.
  - `PUT /bookings/{id}/note` `{summary ≤ 8000}`: the therapist confirms.

### 5. Gemini: `core/gemini.py`

- **`_generate(parts)`:**
  - A POST to `generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent`
    with the `x-goog-api-key` header, via `urllib`, with a 120-second timeout.
  - Errors raise `GeminiError` (rate limit or failure); the body is never logged.
- **`transcribe(wav: bytes) -> str`:** the audio goes as `inline_data` (`audio/wav`) with a
  fixed Persian instruction:
  - write down exactly what is said, with no commentary;
  - one sentence per line, each starting with its `[mm:ss]` in the piece;
  - nothing at all if silent.
  - Five minutes of 16 kHz mono 16-bit audio is about 9.6 MB, under the 20 MB inline limit,
    so the Files API is not needed and nothing is stored at Google beyond the request.
- **`summarise(transcript: str) -> str`:** a fixed Persian instruction with the sections
  "موضوعات مطرح‌شده", "توافق و تمرین" and "موارد پیگیری".
  - The instruction says not to diagnose, not to add anything not said, and that the result
    is a draft for the therapist.
- **Settings:**
  - `GEMINI_API_KEY` and `GEMINI_MODEL` come from the environment. The model is a current
    free Flash model in AI Studio, chosen at deploy time.
  - Tests use a fake: `gemini._generate` is monkeypatched, and no test calls Google.

### 6. The assistant worker: `core/management/commands/session_assistant.py`, `core/assistant.py`

- **Main loop:** an asyncio loop runs one LiveKit SDK client per active room. Every 30
  seconds it finds bookings that:
  - are inside the window;
  - are `booked`;
  - have both parties holding `session_ai`;
  - and are not joined yet.

  It then joins those rooms as `assistant` (subscribe only, publishing nothing).
- **For each remote audio track:**
  - `AudioStream` resamples to 16 kHz mono, and the PCM is buffered in memory with the
    piece's start on the session clock.
  - Every five minutes, wrap the buffer with stdlib `wave` and check consent again.
  - Send it to `gemini.transcribe` in a worker thread. The `[mm:ss]` lines move to the session
    clock (`assistant.lines`) and go to `notes.append`, and the buffer is dropped.
- **Consent:** every 5 seconds the room loop checks that both still agree and the note still
  exists. A withdrawal makes the assistant leave at once, and nothing buffered is sent.
- **Session end:** when the window closes, or both people leave for five minutes, flush the
  last pieces, call `gemini.summarise`, then `notes.draft`, and leave. If nothing was said,
  the note is deleted.
- **Failures:**
  - A failed piece is retried up to three times with backoff, then skipped. The transcript
    gets "[بخشی از جلسه ثبت نشد]", so the therapist knows.
  - A worker restart loses at most the current piece.
- **Dependency:** the `livekit` Python SDK (the realtime client), with ADR 0007. It is the
  only way to receive a room's audio. `livekit-agents` is not used: its job dispatch and
  plugins are more than one subscribe-only listener needs.
- **Thin glue:** the command holds only the loop. The `core/assistant.py` functions (`hear`,
  `finish`, `allowed`, `lines`) are tested with a fake Gemini; the LiveKit glue is checked by
  hand on the local stack.

### 7. Deploy

- **`livekit`:**
  - The `livekit/livekit-server` image (v1.13.11) pinned by digest.
  - `--node-ip` is `LIVEKIT_NODE_IP`, the public IP, because Cloudflare proxies the site's
    name but not media.
  - `deploy/livekit.yaml` sets `rtc.tcp_port: 7881`, `rtc.udp_port: 7882` (one muxed UDP
    port), and `turn.enabled` with UDP 3478. The keys come from `LIVEKIT_KEYS`.
  - `room.empty_timeout: 300` and `max_participants: 3`. Logging is at `warn`, which holds no
    addresses.
  - Port 7880 is published on localhost only, for nginx.
- **`assistant`:** the API image running `python manage.py session_assistant`, as the app
  role. The app and the assistant reach LiveKit at `http://livekit:7880` (`LIVEKIT_HOST`).
- **nginx:** `location /livekit/` proxies the WebSocket to `127.0.0.1:7880`, so signalling is
  same-origin and the CSP stays `'self'`.
- **The reminders loop** also runs `python manage.py expire_notes`.
- **`.env.example`:** `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `LIVEKIT_NODE_IP`,
  `GEMINI_API_KEY` and `GEMINI_MODEL`. Production refuses to start without the LiveKit
  secret.
- **`deploy/README.md`:** the firewall ports (TCP 7881, UDP 7882, UDP 3478), and the
  free-tier launch gate.
- **ADR 0007:**
  - Self-hosted LiveKit for calls, with the `livekit` Python SDK for the listener.
  - The vendored `livekit-client` JS, pinned with its SHA-256.
  - Gemini over plain HTTPS, with no Google SDK.

### 8. Web

- **`frontend/vendor/livekit-client-2.24.1.umd.js`:** the npm release, served from our own
  origin and loaded only on the call screen (ADR 0006: no build step, no CDN).
- **`call.js` (new), at `#bookings/call/<booking>` and `#slots/call/<booking>`:**
  - `GET` the call, `new LivekitClient.Room()`, `connect(wss://<origin>/livekit, token)`,
    then enable camera and microphone (on refusal, microphone only).
  - Attach the other person's tracks, and show "دستیار یادداشت در جلسه است" while the
    `assistant` participant is present.
  - Mute, camera and leave buttons; the status comes from the room's connection events. A
    "پخش صدا" button appears when the browser blocks autoplay.
  - Any navigation, or the window closing, leaves the call.
- **`client.js`:**
  - The join button on bookings inside the window. Such a booking stays under "upcoming"
    until its call closes; moving and cancelling stop at the start.
  - "خلاصهٔ جلسه" under past bookings that have a confirmed summary (`BookingOut.summary`).
- **`therapist.js`:**
  - The join button on booked slots, with no cancelling after the start.
  - A "خلاصه‌ها" tab listing drafted and confirmed notes. Each opens to a textarea to edit,
    "تأیید و ارسال به مراجع", and the transcript folded below it.
- **`app.js`:** the account screen gets a "خلاصهٔ هوشمند جلسه" switch for both roles, showing
  the consent text (who gets what, and that the therapist reviews), using the existing consent
  routes.

## Alternatives rejected

- **Google Meet or Teams:** transcripts need paid plans, sanctions block accounts, Persian
  support is weak, both people need outside accounts, and we cannot enforce the booking
  window.
- **Our own peer-to-peer WebRTC (the earlier draft):** more of our own code, and there is no
  server-side point for a listener to get audio.
- **Jitsi:** several services, and transcription goes through Jigasi; LiveKit has a direct SDK
  for a listener.
- **Recording with LiveKit Egress, then transcribing the file:** it needs Redis, an egress
  service and audio files at rest. Clinical audio on disk is worse than five minutes in memory.
- **Self-hosted Whisper:** it keeps audio in-house, but needs a GPU host. Gemini was chosen
  for now; a self-hosted model can replace `gemini.transcribe` later without changing the
  rest.
- **The `google-genai` and `livekit-api` packages:** they add dependencies for one POST each.
  `urllib` and a handmade JWT cover them.
- **Showing the AI summary to the client directly:** that breaks AGENTS.md §1.7. The
  therapist confirms first.

## Risks

- **Clinical data reaches Google.** It is limited by both parties' consent, by sending no
  identifiers, and by using the free tier only before launch, on invented data. The paid key
  is a launch gate written in `deploy/README.md`. If it is skipped, real sessions could be
  used by Google.
- **Gemini is unreachable from Iran.** If the server moves into Iran the summary stops; the
  call keeps working.
- **Free-tier rate limits:** pieces are retried, and a missing piece is marked in the
  transcript.
- **LiveKit is a public network service:** it holds its own keys, the ports are documented,
  and rooms need a token that Django issues.
- **A wrong summary:** the therapist must confirm it, the instruction forbids diagnosis, and
  the client never sees an unconfirmed draft.
- **Memory:** five minutes of audio for two speakers is about 20 MB per room, so a few rooms
  at once is fine for one worker.
