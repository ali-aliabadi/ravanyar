---
id: SPEC-0018
---

## Approach

Use `MediaRecorder` in the journal. Keep the preview in a browser object URL and release it on
discard and navigation. Use the existing memory-only file upload and journal owner key. Serve
the encrypted entry's decoded audio from a dedicated authenticated, non-cacheable endpoint.

## Risks

Browser permission prompts can outlive a screen. Release any late stream. Treat MIME metadata
as untrusted, verify a supported header, bound the bytes, and never store unencrypted temp files.
Before release, apply the exact upload location in `deploy/nginx-margin.conf` so the proxy passes
the bounded request through without buffering the clip to disk. Enable new uploads through
`RAVANYAR_VOICE_JOURNAL_UPLOADS` after validating the proxy.
