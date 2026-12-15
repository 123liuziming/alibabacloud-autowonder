# Install and roll back

Confirm the [Java agent `5.3.0-autowonder` package](https://arms-apm-cn-beijing.oss-cn-beijing.aliyuncs.com/5.3.0-autowonder/ArmsAgent.zip)
is available before making changes. Install or update Pilot and its hooks first.

## Executor running Qoder CLI

Follow the [CloudMonitor 2.0 AI Coding Agent guide](https://help.aliyun.com/zh/cms/cloudmonitor-2-0/ai-application-access-ai-coding-agent/)
on the machine that launches Qoder CLI. Use the executor's OS user, `HOME` and
Qoder configuration directory. Confirm that Qoder CLI is installed, signed in
and has created its settings. Back up existing Pilot configuration and hooks.
Preserve other agents, destinations and update policies on shared installations.

In the [selected workspace](endpoints.md), open **AI Coding Agent** in
CloudMonitor 2.0 and initialize the approved resources.

For **containers and Kubernetes**, follow the container section of the guide.
Mount the runtime settings, inject hooks before launching Qoder and check
`loongsuite-pilot hook status --agents qoder --json` inside the workload.
Apply the upstream and privacy settings below through the mounted config.

For **host installations** follow these steps.

1. Copy the console-generated installation command for the executor's OS.
   Use a private terminal with history and tracing disabled. The LicenseKey
   can be visible in process arguments. Keep the command out of chat and logs.
2. Check that Trace collection is enabled (`--collect-trace true` on Linux/macOS).
   Keep the generated CMS endpoint, workspace and LicenseKey together. Use a
   service name prefix distinct from the control plane. For a dedicated
   trace-only executor, set `--collect-log false`. Enable SLS log collection
   only when approved, using the supplied SLS settings.
3. Run the command and select **Qoder** (`qoder`). The host installer deploys
   hooks and starts Pilot. Before resuming tasks, merge the following settings
   into the executor's `~/.loongsuite-pilot/config.json` for upstream linking
   and content privacy. Preserve the generated CMS settings and check for
   `LOONGSUITE_PILOT_*` environment overrides.

   ```json
   {
     "upstreamLink": { "enabled": true },
     "agents": { "qoder": { "captureMessageContent": false } },
     "otlpTrace": { "captureMessageContent": false, "debug": false }
   }
   ```

4. Run `loongsuite-pilot restart`, then `loongsuite-pilot status` and
   `loongsuite-pilot info`. Confirm the Pilot Stop hook in Qoder's effective
   settings, especially with a custom `QODER_CONFIG_DIR`. Use a fresh session.

**AutoWonder compatibility.** The Runtime must support
`AGENT_ENVIRONMENT_VARIABLES_V1`. Each dispatch supplies `TRACEPARENT` for
trace linking and JSON in `LOONGSUITE_PILOT_SPAN_ATTRIBUTES` for task fields.
Keep both scoped to that dispatch. The Qoder hook in Pilot 1.23.0 reads only
comma-separated `key=value` pairs. A trace can link while CLI task fields are
missing. Verify [JSON support](https://github.com/alibaba/loongsuite-pilot/pull/771)
in the installed collector and hooks before reporting full coverage.

## Control plane on ECS

The standard [systemd unit](../../deploying-autowonder-on-alibaba-cloud/assets/systemd/autowonder.service)
runs as `autowonder`, loads `/etc/autowonder/autowonder.env` and executes
`/opt/autowonder/runtime/bin/java -jar /opt/autowonder/current/auto-wonder.jar`.
Verify the live unit and any overrides first. Keep additions outside the
release symlink and the deployment-owned environment file. If the service
is managed differently, apply equivalent settings through its owner.

1. Extract the full `5.3.0-autowonder` distribution into a new directory.
   Point `-javaagent` at the extracted entry JAR. The module is built in.
   Remove any previous standalone AutoWonder extension to avoid loading it
   twice. Preserve unrelated extensions.
2. Keep code root-owned and readable by the service account. Respect
   `ProtectSystem=strict` and `ProtectHome=true`. Route agent logs to an
   approved writable directory under `/var/lib/autowonder` and configure rotation.
3. Back up the affected files, retaining owner, mode and absence. Render
   this template with the [CMS settings](endpoints.md), actual JAR path and
   service name. Merge existing JVM options. systemd reads literal values.
   Keep the LicenseKey out of JVM options, which the JVM can echo.

   ```ini
   ARMS_APP_NAME=autowonder-control
   ARMS_REGION_ID=<CMS_REGION>
   ARMS_LICENSE_KEY=<LicenseKey>
   JAVA_TOOL_OPTIONS="-javaagent:/opt/autowonder-observability/agent/aliyun-java-agent.jar -Dotel.instrumentation.autowonder.enabled=true -Darms.workspace=<WORKSPACE> -Dprofiler.network.strategy=<INTRANET_OR_PUBLIC> -Dapsara.apm.collector.secure_transport_enabled=true -Dapsara.apm.collector.force_use_one_endpoint=true"
   ```

4. Transfer the rendered file to `/etc/autowonder/observability.env` as
   root:root 0600. Use a dedicated drop-in at
   `/etc/systemd/system/autowonder.service.d/90-observability.conf`.
   Never source the systemd file in a shell. No application rebuild is required.

   ```ini
   [Service]
   EnvironmentFile=/etc/autowonder/observability.env
   ```

5. Use the deployment skill's [rolling procedure](../../deploying-autowonder-on-alibaba-cloud/references/upgrade-runbook.md)
   for traffic drain and re-entry. On the selected node, run via Cloud Assistant
   and require terminal success. Set `HEALTH_URL` to the node's local
   `/checkpreload.htm` URL using its configured listener and port. Stop on
   failure and restore the canary before touching another node.

   ```bash
   set -eu
   : "${HEALTH_URL:?Set the local AutoWonder health URL before restarting}"
   systemctl daemon-reload
   systemctl restart autowonder.service
   systemctl is-active --quiet autowonder.service
   for attempt in $(seq 1 30); do
     if [ "$(curl -fsS --max-time 3 "$HEALTH_URL")" = success ]; then
       exit 0
     fi
     sleep 2
   done
   exit 1
   ```

Confirm database and Redis connectivity, agent initialization, application
health and log volume before continuing. Never enable continuous stdout span
export or unbounded debug logging. Health only proves liveness. A single
node restart needs a maintenance window. For multiple nodes wait for the
canary to return to service before moving on.

**Optional module flags.** Leave task names and relation types off unless the
operator opts in. Use `-Dotel.instrumentation.autowonder.task-name-fallback=true`
only when a name cannot be resolved from the task ID.
`-Dotel.instrumentation.autowonder.reference-types=true` permits explicitly
provided relationship types. To reduce database noise, review the impact
of disabling individual instrumentations such as
`-Dotel.instrumentation.jdbc.enabled=false` and
`-Dotel.instrumentation.mybatis.enabled=false` first. These flags affect the
whole JVM.

## Rollback

- On one drained ECS node at a time restore only the previous observability
  drop-in and secret file (remove them if newly created), reload systemd,
  restart and repeat the health checks. Remove unreferenced new agent files
  only after rollback is healthy. Keep the base deployment and its environment.
- Restore the executor's protected configuration, original hook entries,
  package pointer and running state. Use the documented uninstaller only for
  a new dedicated installation and only when approved. Do not purge shared
  history or other agents' hooks.
- Remove temporary credential copies. Preserve a non-secret record of desired
  settings, versions, hashes and target identities for future upgrades and
  replacement ECS nodes. Recheck the drop-in and hooks after each upgrade.
  Disabling collection does not delete cloud data or billing resources.
