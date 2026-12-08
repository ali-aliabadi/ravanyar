# Plan

Give live checkout its own exact proxy path. Strip untrusted return query fields
before Django and Uvicorn can log them. Redirect to a same-origin browser fragment;
use the existing signed-in verification endpoint for any transaction action.
