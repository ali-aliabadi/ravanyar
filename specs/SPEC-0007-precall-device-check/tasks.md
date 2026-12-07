---
id: SPEC-0007
---

| Task | Acceptance check |
|---|---|
| Add the preparation screen to both existing call routes | Open as an invented client or therapist. Inspect that neither media nor the call API is requested until the participant chooses an action. |
| Check the camera and microphone separately | In Firefox, grant video and refuse audio. Check the independent result messages and that acquired tracks end, including a grant after leaving. |
| Join and retry with the existing call window | Skip device checks and join. Simulate a failed connection and verify the join button is available again. Existing backend integration tests cover unauthorized and out-of-window joins. |
