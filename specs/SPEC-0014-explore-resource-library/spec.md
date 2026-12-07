---
id: SPEC-0014
title: Browse educational resources by topic
status: draft
goal: 2
data: none
---

## Problem

Clients cannot browse educational resources from Ravanyar between appointments.

## Outcome

Explore lists a small set of educational resources with their publisher and language. Clients
can filter by topic and open the original publisher's page, including a Persian WHO guide.

## Scope

A static collection of publisher links and an in-memory topic filter. The collection makes
no individualized recommendations. Therapist assignment, accounts' reading history and
clinical or editorial approval workflows are separate work.

## Acceptance criteria

- [ ] The client can see all resources or filter the collection by topic.
- [ ] Every resource shows its publisher and language and links directly to that publisher.
- [ ] Topic selection makes no request and writes nothing to the browser or server. External
  resources open separately without receiving the Ravanyar referrer.
