# Watchlist / Lapis notifications

watchlist.json reloads on live sweeps. Defaults: A388, B744/B748 within 50 NM,
900-second cooldown, background_monitoring=true, lapis_notifications=true.
Existing feed loop continues when hidden if enabled and background_monitoring.
No second poller; existing cadence and 429 backoff retained. Feed coverage is
expanded to largest enabled rule radius +3 NM (minimum 60 NM).

Eight-second panel banner, plus durable watch-runtime outbox. The Lapis task
`task-1790228355551-d2dba1f8` checks every minute, notifies in its scheduled
runner context, then acknowledges delivered ids. This is an agent-backed
scheduled task, not a direct instantaneous push API. Scheduling/runner overhead
can add latency. Notifications older than five minutes are discarded. Delivery
is best effort / at least once: a crash after sending but before acknowledgement
can duplicate a notification. No sounds or input bindings are added.

Queue/state shared via group-writable watch-runtime directory (2770), files
0660. Service user must belong to its group or be granted equivalent ACL access.
Queue errors are logged and do not stop flight polling.

Cooldown and observed inside/outside state are saved using wall-clock timestamps
and restored after restart. A fresh observation more than 2 NM outside radius
re-arms a match; disappearance/stale data alone does not. Missing an exit can
suppress a subsequent entry. Types and registrations match raw feed fields,
not delayed enrichment. Unknown/over-30-second position age is excluded.

To stop background feed set background_monitoring=false. To disable rules set
enabled=false. To stop push queueing set lapis_notifications=false; pause the
Lapis scheduled task separately to stop notification runner executions.
Rules must have unique names and types/registrations lists, radius <=250 NM.
Example: {"name":"My plane","registrations":["N123AB"],"radius_nm":20}.
