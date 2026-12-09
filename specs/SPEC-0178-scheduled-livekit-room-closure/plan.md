# Plan

Record the room's closure time alongside provisioning, and pull that time forward
inside the same transaction as cancellation or withdrawal. Let the immediate callback
and the background worker use one close operation. Keep completed closure metadata for
a day so the app can reject an attempt to reopen the same room.
