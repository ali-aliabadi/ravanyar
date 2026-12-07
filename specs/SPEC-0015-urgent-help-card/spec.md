---
id: SPEC-0015
title: Make urgent help reachable from every screen
status: draft
goal: 2
data: none
---

## Problem

The existing note in the sign-in terms is hard to find if someone needs urgent help during use.

## Outcome

A visible Persian help control opens an urgent-help card from the shared header, including
before sign-in. It points to the local emergency service where the person is, and labels
Iran's medical emergency option with a direct phone action.

## Scope

The card provides directions to emergency services. It does not collect crisis details,
infer location, diagnose, or connect the person to a Ravanyar crisis response team.

## Acceptance criteria

- [ ] The card opens and closes by keyboard and mouse before and after sign-in.
- [ ] The Iran action exposes the verified medical ambulance number, states that it applies
  in Iran, and contacts the phone app only when selected.
- [ ] Opening or closing the card makes no server request or persistent change.

## Reference

[FCDO guidance on the Iran medical emergency number](https://www.gov.uk/foreign-travel-advice/iran/health)
