# 7. Calls on self-hosted LiveKit; AI summaries through the Gemini API

**Status:** accepted
**Date:** 2026-11-30

## Context

SPEC-0005 lets a client and a therapist meet online at a booked time and, if both agree, get
an AI summary that the therapist confirms. Calls must be reachable from Iranian networks,
must not hand a third party the fact that someone is in therapy, and need one point on the
server where consented audio can be heard. Google Meet and Microsoft Teams fail all three:
sanctions, paid transcription, and outside accounts. Browser-to-browser WebRTC has no server
point to listen from. Jitsi needs several services and a separate gateway for audio.

## Decision

- **Calls:** a self-hosted LiveKit server (`livekit/livekit-server`, Apache-2.0), pinned by
  digest in `deploy/compose.yml`. Django issues the join tokens: a HS256 JWT built with the
  standard library (`core/rooms.py`), so there is no `livekit-api` package.
- **Browser client:** `livekit-client` 2.24.1 (Apache-2.0), vendored in `frontend/vendor/` and
  loaded only on the call screen, keeping ADR 0006's rules (no build step, no CDN, CSP
  `'self'`). It is the npm release, checked against the registry's sha512 integrity.
  `livekit-client-2.24.1.umd.js` has SHA-256
  `5527d144aeca06079576f0c0fd6e72d23752f424708023afd87a1d78837a46d9`.
- **Listener:** the `livekit` Python package (the realtime SDK; numpy and protobuf come with
  it). It is the only way to receive a room's audio on the server. `livekit-agents` was not
  taken: its job dispatch and plugins are more than one listener that says nothing needs.
- **Speech to text and summary:** Google's Gemini API over plain HTTPS with `urllib`
  (`core/gemini.py`), with no Google SDK. The model is a setting, `gemini-flash-latest` by
  default.

## Consequences

- Media passes through our server in the clear: that is what lets the assistant hear it.
  LiveKit's end-to-end encryption would rule out the summary, so it is off.
- Server bandwidth grows with calls, at about 1-2 Mbit/s each way per call.
- Clinical speech goes to Google, only under both people's consent. The free tier may use it
  to improve Google's products, so it is for invented data only. A paid key is a launch gate
  (`deploy/README.md`).
- Gemini does not serve Iran, so the assistant must run outside Iran. Transcription sits
  behind two functions, `gemini.transcribe` and `gemini.summarise`, so a self-hosted model
  (for example Whisper) can replace them without touching the rest.
- Upgrading LiveKit means a new digest in compose and a new vendored file with its checksum
  here.
