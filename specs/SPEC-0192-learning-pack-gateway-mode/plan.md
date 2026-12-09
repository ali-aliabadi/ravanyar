# Plan

Keep the existing reviewed-offer and entitlement service. Persist the gateway
binding separately, then use it to select the provider for start, resume and
verification. Reuse the guarded callback and add a learning-pack destination
that never treats the callback as confirmation.
