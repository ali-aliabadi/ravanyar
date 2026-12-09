# Plan

Add a cancellation timestamp with a database constraint that limits it
to undispatched demo receipts. Use the delivery row lock for cancellation
and dispatch. Reuse the private buyer receipt to present the action.
