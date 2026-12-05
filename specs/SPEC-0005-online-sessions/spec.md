---
id: SPEC-0005
title: Meet online, with an optional AI summary of the session
status: implemented   # draft | approved | implemented | superseded
goal: 1         # which goal in docs/goals.md this serves
data: clinical      # none | identifying | clinical - see AGENTS.md §1.4-§1.5
---

## Problem

A client can book a verified therapist (SPEC-0004), but at the booked time the two have
nowhere to meet. Goal 1 says the client "meets online" and that care "continues across
sessions instead of restarting each time"; feature 2 of the product document says access to
the session opens at the set time. After a session nothing is written down, so the next
session starts from memory. Feature 1 asks for a summary the therapist reviews before it
counts.

## Outcome

- **Meeting.**
  - From ten minutes before a booked session until ten minutes after its 50 minutes, the client
    and the therapist each see "ورود به جلسه" and meet by video or audio in the browser.
  - The call runs on Ravanyar's own LiveKit server.
  - Nobody else can enter, and neither person sees the other's IP address.
- **Summary, only if both agree.**
  - If the client and the therapist have both turned on "خلاصهٔ هوشمند جلسه", a note-taking
    assistant joins the call, shown to both as "دستیار یادداشت".
  - It listens and never speaks. Each person's speech becomes text through Google's Gemini
    API.
  - After the session it drafts a summary: the topics, what was agreed, the exercises, and
    what to follow up.
  - The therapist edits and confirms the draft, and then both the therapist and the client
    see the confirmed summary.
  - If either of them has not agreed, or turns it off, no assistant joins and nothing leaves
    the call.

## Scope

**In:**

- **The call:**
  - A self-hosted LiveKit server, and a LiveKit room per booking.
  - Django issues the join token. It goes only to the booking's client or therapist, only
    while the booking is `booked`, and only inside the window (start − 10 min to start + 60
    min). It expires when the window closes.
  - Mute, camera off (audio only), leave and rejoin.
- **Consent to AI notes** (AGENTS.md §1.6):
  - A new optional consent, `session_ai`, versioned like the terms. Every account sees it
    off.
  - Its text says that the speech of the session is sent to Google (Gemini API) to be turned
    into text and summarised. It also says that the therapist reviews the summary, and that it
    can be turned off at any time.
  - It is never required to use Ravanyar.
- **The assistant:**
  - A worker joins a room only when both parties hold the current `session_ai` consent.
  - It turns each person's audio into text in five-minute pieces through Gemini, labelled
    "مراجع" or "درمانگر".
  - When the session ends it asks Gemini for a draft summary. It never speaks in the call and
    never writes to either person directly.
  - If either party withdraws consent during the session, it leaves, and what it collected for
    that session is deleted.
- **The note:**
  - The transcript and the draft are stored encrypted under the client's data key.
  - Only the booking's therapist reads the draft and the transcript, and each read is logged.
  - The therapist edits and confirms the draft. After that the client reads the confirmed
    summary, and the therapist can still read it.
  - The transcript is deleted when the summary is confirmed, or 14 days after the session,
    whichever is first. An unconfirmed draft is deleted with it.
- **Deletion:** cancelling or moving a booking ends its room; deleting either account
  removes that booking's notes.
- **Web:**
  - The join button on both sides.
  - A call screen with the other person's video, one's own video, the "دستیار یادداشت" sign
    when it is present, and mute, camera and leave buttons.
  - The consent switch under the account, with its full text.
  - For the therapist, "خلاصهٔ جلسه" with the draft to edit and confirm; for the client, the
    confirmed summary under the booking.
- **Deploy:**
  - LiveKit and the assistant worker in the deploy stack.
  - The settings: LiveKit keys and URL, the Gemini key, and the model name.

**Out:**

- **Keeping audio or video.** Nothing is recorded to a file; audio is held in memory for
  five-minute pieces only.
- **The assistant speaking**, answering questions, or chatting with the client. That is the
  Goal 2 assistant, with its own crisis protocol.
- **AI anything beyond a draft summary:** diagnoses, risk scores, or suggested treatments.
- **The mental-health record** across sessions (its own spec). This spec stores one note per
  booking.
- **Group calls and workshops** (feature 9), chat, and screen sharing.
- **A per-session switch.** The consent is per account; turning it off before a session is the
  way to skip one.
- **Payment, refunds and no-shows.**

## Acceptance criteria

Call:

- [ ] Given a booked session, when its client or therapist asks to join inside the window,
  then they get a LiveKit token for the booking's room, valid until the window closes, with
  identity `client` or `therapist` and no account id or phone in it.
- [ ] Given a time outside the window, or a cancelled or moved booking, then 409; anyone else
  gets 404.
- [ ] Given the token, it verifies as an HS256 JWT under the LiveKit secret, with the room
  name equal to the booking id.

Consent and assistant:

- [ ] Given a new account, `session_ai` is off, and the app works without it (it is not among
  the consents every route requires).
- [ ] Given both parties consented, when the worker looks for rooms, then it joins this
  booking; given either one not consented, or a version older than the current one, then it
  does not.
- [ ] Given audio pieces, then each is sent to Gemini with only the audio and a fixed
  instruction (no name, phone, or id), and the text returned is stored encrypted under the
  client's key with its speaker label.
- [ ] Given the session ends, then a draft summary is stored encrypted. The client cannot read
  it, and the therapist can, with a `session_note` access-log row.
- [ ] Given the therapist confirms (with or without edits), then the client reads the
  confirmed summary, and the transcript is deleted.
- [ ] Given a party withdraws consent during the session, then the worker leaves and that
  booking's transcript and draft are deleted.
- [ ] Given 14 days pass without a confirmation, then the transcript and draft are deleted.
- [ ] Given another therapist, or a client asking for someone else's note, then 404.
- [ ] Given a Gemini error or a rate limit, then the piece is retried later, nothing about it
  is logged except the booking id, and the call is unaffected.
- [ ] Given account deletion, then that person's notes are unreadable (key shredded) and their
  rows are gone.
- [ ] Given no token, then 401 on every new route (default deny).

## Data

- **Stored:** per booking, an optional session note: the transcript (speaker-labelled text)
  and the summary (draft, then confirmed), with a status and timestamps. Both are clinical.
  The room exists only in LiveKit's memory during the call; nothing about it is stored.
- **Encrypted:** the transcript and the summary, under the client's data key, with the row
  location as associated data (ADR 0004). The call media is encrypted in transit (DTLS-SRTP)
  to our LiveKit server, which relays it and hands audio to the assistant only under consent.
- **Consent:** `session_ai`, versioned, from both the client and the therapist, since both
  voices are sent. Checked before the assistant joins and again before each piece is sent.
  Withdrawal stops the assistant at once and deletes that session's unconfirmed data. A
  confirmed summary stays: the therapist confirmed it, so it is no longer an AI draft
  (AGENTS.md §1.7).
- **Retention:** short for the transcript, while the account exists for a confirmed summary.
  - The transcript lasts until confirmation, or 14 days at most.
  - The confirmed summary lasts while the client's account exists; deleting the account
    shreds the key.
  - Audio is held in memory for five minutes at a time and never written to disk.
- **Access:** only the two people of the booking, each read logged.
  - The booking's therapist reads the transcript and the draft (purpose `session_note`,
    logged).
  - The client reads the confirmed summary of their own bookings.
  - Nobody else, admins included, reads either.
- **Sent outside:** to Google (Gemini API), only under both parties' consent:
  - the session's speech in five-minute audio pieces;
  - then the transcript text, to draft the summary.
  - No name, phone, account id, or therapist identity goes with them.
  - **Free tier:** before launch the free tier of Google AI Studio is used, on invented data
    only. Under the free tier Google may use submitted content to improve its products, and
    people may review it. Real people's sessions must not go there: switching the key to a
    paid (billing-enabled) project, where content is not used that way, is a launch gate for
    this feature.
  - Nothing goes to any other party.

## Open questions

- **Access from Iran.** The Gemini API is not offered to Iran, so the assistant must call it
  from a server outside Iran. Where the production server will live decides whether this
  works as designed.
- **Persian quality** of Gemini's transcription and summaries on real therapy speech is
  unmeasured. It must be checked on invented role-played sessions before launch.
- **Free-tier limits.** About 20 Gemini calls per summarised session, against a small daily
  free quota, means only a few sessions a day can be summarised before launch.
- **Restrictive networks.** LiveKit's TURN over TLS on 443 needs its own host name and
  certificate. Enable it if UDP fails on Iranian networks in staging.
- **The summary's shape** (sections and length) should be agreed with a clinician.
