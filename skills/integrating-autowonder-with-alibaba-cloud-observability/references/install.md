# Install and roll back

Confirm the [Java agent `5.3.0-autowonder` package](https://arms-apm-cn-beijing.oss-cn-beijing.aliyuncs.com/5.3.0-autowonder/ArmsAgent.zip)
is available. Back up affected settings and hooks. Keep secrets out of chat,
Git and Cloud Assistant commands and logs.

## Executor running Qoder CLI

Install Pilot using the [CloudMonitor AI Coding Agent guide](https://help.aliyun.com/zh/cms/cloudmonitor-2-0/ai-application-access-ai-coding-agent/)
with Qoder CLI's OS user, `HOME` and any custom `QODER_CONFIG_DIR`.

Open **AI Coding Agent** in the selected workspace and initialize the approved
resources. For **containers and Kubernetes**, use the guide's container procedure,
mount the settings below and inject hooks before launching Qoder.

1. On a **host**, get the command generated for its OS and network.
   Keep Trace enabled (`--collect-trace true` on Linux/macOS) and use
   a distinct service prefix. Set `--collect-log false` for a dedicated trace-only
   executor. Preserve existing destinations and policies on shared hosts.
2. The command contains a LicenseKey. Run it in a private session with history
   and tracing disabled. Select **Qoder** (`qoder`).
3. Merge these settings into `~/.loongsuite-pilot/config.json` without replacing
   the generated CMS configuration or other agents' settings.

   ```json
   {
     "upstreamLink": { "enabled": true },
     "agents": { "qoder": { "captureMessageContent": false } },
     "otlpTrace": { "captureMessageContent": false, "debug": false }
   }
   ```

4. Run `loongsuite-pilot restart` to apply the changes.

AutoWonder Runtime uses `AGENT_ENVIRONMENT_VARIABLES_V1` to pass `TRACEPARENT`
and `LOONGSUITE_PILOT_SPAN_ATTRIBUTES` per dispatch. Pilot 1.23.0 lacks
[JSON support for task attributes](https://github.com/alibaba/loongsuite-pilot/pull/771).

## Control plane on ECS

1. Extract the full agent outside the application release directory. Check the
   active [systemd unit](../../deploying-autowonder-on-alibaba-cloud/assets/systemd/autowonder.service).
   Keep agent files root-owned and readable by `autowonder`. Write agent logs
   under `/var/lib/autowonder` for `ProtectSystem=strict`.
2. Render `/etc/autowonder/observability.env` as `root:root` mode `0600` with
   the [CMS settings](endpoints.md) and actual JAR path. Merge existing JVM
   options, omitting any standalone copy of the bundled AutoWonder module.
   Use literal values and keep the key out of JVM options.

   ```ini
   ARMS_APP_NAME=autowonder-control
   ARMS_REGION_ID=<CMS_REGION>
   ARMS_LICENSE_KEY=<LicenseKey>
   JAVA_TOOL_OPTIONS="-javaagent:/opt/autowonder-observability/agent/aliyun-java-agent.jar -Dotel.instrumentation.autowonder.enabled=true -Darms.workspace=<WORKSPACE> -Dprofiler.network.strategy=<INTRANET_OR_PUBLIC> -Dapsara.apm.collector.secure_transport_enabled=true -Dapsara.apm.collector.force_use_one_endpoint=true"
   ```

3. Add `/etc/systemd/system/autowonder.service.d/90-observability.conf`.

   ```ini
   [Service]
   EnvironmentFile=/etc/autowonder/observability.env
   ```

4. Drain one node at a time. Through Cloud Assistant, run
   `systemctl daemon-reload` and `systemctl restart autowonder.service`.
   Confirm the unit is active, the agent loaded and the node's
   `/checkpreload.htm` returns `success` before restoring traffic.
   Stop the rollout on failure.

Task names and relation types are opt-in. Use
`-Dotel.instrumentation.autowonder.task-name-fallback=true` only when a name
cannot be resolved by ID. Use `-Dotel.instrumentation.autowonder.reference-types=true`
for explicit relationships.

## Rollback

- **ECS** — Restore the previous drop-in and environment file, removing those
  newly created. Repeat the rolling restart and health checks above.
- **Executor** — Restore Pilot's previous configuration, hooks, package and
  running state. Only uninstall a new dedicated installation. Keep shared data.
