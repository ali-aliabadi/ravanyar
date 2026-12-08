---
id: SPEC-0036
title: Let clients and therapists install the Ravanyar web app
status: draft
goal: 1
data: none
---

Supported browsers can install the existing Ravanyar site with its Persian name and icon.
The guide explains where to find the install control. Opening the installed app follows
normal sign-in and account behavior.

## Acceptance criteria

- [ ] A supporting browser recognizes the manifest and both icon sizes.
- [ ] The installed app starts at the site root without private information in the URL or manifest.
- [ ] The existing site continues to open normally in browsers without an install control.
- [ ] No service worker, offline storage or extra network origin is added.
