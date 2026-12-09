# Plan

Add a small, authenticated workshop broadcast API backed by existing seat and room
lifecycle state. Bind start and authorization decisions to a locked workshop. Use
separate LiveKit grants for the organizer and hidden viewers. Reuse the durable room
deadline and close affected rooms after publication withdrawal, loss of facilitator
approval, or account erasure.
