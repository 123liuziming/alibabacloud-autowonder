# Interpret a linked Qoder trace

For a fresh direct dispatch the following is a representative **structure**.
Only expect operations that actually ran. The control plane observes Runtime
milestones and the CLI collector reads native session data.

```text
autowonder.enqueue
├── autowonder.queue
└── autowonder.dispatch
    ├── autowonder.executor.select
    ├── autowonder.context.assemble
    ├── autowonder.package.build
    ├── autowonder.admit
    ├── autowonder.dispatch_to_first_turn
    │   ├── autowonder.ws.send
    │   ├── autowonder.daemon.prepare_step
    │   └── autowonder.daemon.start_session
    ├── qoder.startup.open_first_session
    └── enter_ai_application_system
        └── invoke_agent qoder-cli
            └── react step
                ├── chat …
                └── execute_tool …
```

- A queue entry represents a pending dispatch. Retry attempts can produce
  several dispatch spans for one work item. Remote sessions can take the
  Redis publish and WebSocket forward path. Correlation may be incomplete
  after node changes, restarts or timeouts.
- `ws.send` measures the local control-plane write to the daemon.
  `dispatch_to_first_turn` runs from send initiation until the first turn
  or an earlier failure. Expand events for ACK and first progress.
  `daemon.start_session` covers step start to session readiness.
- Pilot can match a fresh transcript to a native run by session, run ID
  and PID. The first-session interval may include command-tree construction,
  registry checks, framework creation and plugin initialization. These overlap
  the daemon's view. Do not add durations or guess missing phases from gaps.
- Use `autowonder.tenant.id`, `autowonder.task.type`, `gen_ai.task.id`
  together. The task ID is the original work item or scheduled run ID.
  Match the attempt by `autowonder.dispatch.id` on the control plane.
  `gen_ai.task.name`, `gen_ai.task.main_task.id` and
  `gen_ai.task.reference_task_ids` depend on explicit metadata and privacy
  settings. If emitted, `gen_ai.task.reference_task_types` follows the
  reference ID order and can distinguish repeated IDs.

| Symptom | Check before changing anything |
| --- | --- |
| Neither service appears | Confirm the CMS workspace and query window, status, account, region, endpoint reachability, TLS, sampling and reporting authorization. Inspect sanitized exporter error categories. |
| Generic Java data only | Confirm module version, enable flag, extension loading on the scheduling node and fresh assignments. Check for another agent or a competing context producer. |
| No CLI spans | Check actual executor user, CLI login, Pilot status, Stop hook, transcript access, config directory and exporter destination. A failed login may precede any transcript. |
| Two traces or missing task ID | Check for Runtime capability, per-assignment presence of `TRACEPARENT` and `LOONGSUITE_PILOT_TASK_CONTEXT`, Pilot version and upstream linking. Never dump the environment or set trace IDs globally. Recovery can propagate identity alone. |
| CLI entry but no startup spans | Check fresh process, supported native logs and a unique run/session match. Resumed or ambiguous sessions can omit startup detail. |
| Health failure or rapid log growth | Pause rollout, check application dependencies and log limits, restore the last healthy canary. |
