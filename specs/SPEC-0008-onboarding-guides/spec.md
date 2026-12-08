---
id: SPEC-0008
title: Explain the first steps for clients and therapists
status: draft
goal: 1
data: none
---

## Problem

Clients and therapists can sign in, but have no role-specific guide to the next actions.

## Outcome

A Persian getting-started tab links each role to the screens they need for their first session.
It remains available from signed-in navigation.

## Scope

The client guide covers therapist discovery, booking, joining a call and consent settings.
The therapist guide covers profile setup, credential review, availability and note review.
The guides use existing actions. Intro videos and new identity checks are separate work.

## Acceptance criteria

- [ ] A signed-in client sees four client steps, each linking to an existing client or account tab.
- [ ] A signed-in therapist sees four therapist steps and links to the existing tools.
- [ ] An admin opening `#guide` falls back to the existing review screen.
