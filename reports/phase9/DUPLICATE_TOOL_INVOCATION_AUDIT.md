# Duplicate operation investigation

Historical fixture-audit.jsonl confirms TWO actual executions (invocation IDs 2 and 3, same PID, same argument digest, approximately 129 ms apart). Two distinct call IDs are not idempotency keys for one operation. The generic multi-tool continuation is consistent with two calls in the chain but does not identify their cause. No corresponding gateway lifecycle trace is available: client retry, repeated requests and scenario dispatch cannot be distinguished retrospectively.

Separately confirmed synthetic defect: LabUpstream.produce with an existing assistant tool chain and no current results selected the original CC-09 instruction and emitted a fresh call. Added four regressions: pending Anthropic chain, historical completed chain, pending Chat chain, and a fresh explicit instruction legitimately repeating arguments. The guard now returns an uncertainty message with no tool events. This is a confirmed path, NOT a proven historical root cause.

Existing Store keeps replay (same call/payload) distinct from conflict, unknown, cancelled and expired results. Error acceptance is not operation success. Concurrent initial identical HTTP requests, lost responses without transcript evidence, cross-restart identity and actual Desktop behavior remain acceptance gaps. Exactly-once external effects are NOT guaranteed. No destructive automatic retry added.
