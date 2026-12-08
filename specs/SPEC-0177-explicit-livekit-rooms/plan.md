# Plan

Call LiveKit CreateRoom with the existing room identifier before issuing a scoped
participant token. Serialize provisioning and closure against the session row. Share
the same pinned HTTP control transport for creation and deletion. Follow the
[LiveKit room management documentation](https://docs.livekit.io/intro/basics/rooms-participants-tracks/rooms/).
