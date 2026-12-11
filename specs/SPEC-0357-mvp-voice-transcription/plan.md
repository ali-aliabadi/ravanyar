# Plan

Use the existing voice-entry owner check, audited playback read and Gemini
adapter. Consume a per-entry consent atomically before handing off the audio.
Return a transient draft to the existing private editor and let the owner
cancel pending work.
