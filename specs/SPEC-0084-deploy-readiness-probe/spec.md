---
id: SPEC-0084
title: Wait for application and database readiness during deployment
status: draft
goal: 1
data: none
---

Staging reported a failed academic release when the app was still starting. The
running release later returned 200 from both the health and database readiness routes.
Deployment should give the app time to answer and confirm that it can reach Postgres.

## Acceptance criteria

- [ ] The deploy script reports success only when both loopback probes return 200.
- [ ] Probes have a short per-request timeout and retry for up to five minutes.
- [ ] A failed deployment reports the latest statuses and app startup logs.
- [ ] Image cleanup runs only after readiness and does not change probe results.
