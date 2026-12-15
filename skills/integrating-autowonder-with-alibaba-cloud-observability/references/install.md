# Install and configure trace probes

## Control-plane JVM

1. Download [ArmsAgent.zip for `5.3.0-autowonder`](https://arms-apm-cn-beijing.oss-cn-beijing.aliyuncs.com/5.3.0-autowonder/ArmsAgent.zip)
   and extract the full directory where the service can read it. Preserve the
   `ArmsAgent/aliyun-java-agent.jar` symlink or use its target JAR directly.
   This build includes the AutoWonder module. Load it only once.
2. Set the following variables in the application's protected environment
   using the [Java reporting settings](endpoints.md). Use the same application
   name for replicas. Keep the LicenseKey out of JVM arguments.

   ```ini
   ARMS_APP_NAME=autowonder-control
   ARMS_REGION_ID=<CMS_REGION>
   ARMS_LICENSE_KEY=<JAVA_LICENSE_KEY>
   ```

3. Add these options to the control-plane JVM before `-jar` or merge them into
   its existing `JAVA_TOOL_OPTIONS` as a space-separated list. Replace the
   example path, workspace and network strategy.
   Choose `INTRANET` for private access or `PUBLIC` for public access.

   ```text
   -javaagent:/opt/ArmsAgent/aliyun-java-agent.jar
   -Dotel.instrumentation.autowonder.enabled=true
   -Darms.workspace=<WORKSPACE>
   -Dprofiler.network.strategy=<INTRANET_OR_PUBLIC>
   -Dapsara.apm.collector.secure_transport_enabled=true
   -Dapsara.apm.collector.force_use_one_endpoint=true
   ```

   These options take effect when the JVM starts. A running JVM needs a restart
   to load the agent.

Task names and relation types are opt-in. Use
`-Dotel.instrumentation.autowonder.task-name-fallback=true` only when a name
cannot be resolved by ID. Use `-Dotel.instrumentation.autowonder.reference-types=true`
for explicit relationships.

## Qoder CLI

1. Install [LoongSuite Pilot](https://help.aliyun.com/zh/cms/cloudmonitor-2-0/ai-application-access-ai-coding-agent/)
   where Qoder CLI runs. Use the same OS user, `HOME` and any custom
   `QODER_CONFIG_DIR`. Enable Trace in the generated [AI Coding Agent](endpoints.md)
   command. For a dedicated trace-only executor on Linux or macOS, use
   `--collect-trace true --collect-log false`. Run the command privately with
   history and tracing disabled. Select **Qoder** (`qoder`) for hook installation.
2. Keep the generated Trace settings. On Linux and macOS the installer maps
   `--cms-endpoint`, `--cms-workspace` and `--cms-license-key` to the `cms` fields
   below. Merge the example into `~/.loongsuite-pilot/config.json` with the
   actual values. Preserve shared collection policies and other agents'
   destinations. Use a distinct service prefix.

   ```json
   {
     "collectTrace": true,
     "cms": {
       "endpoint": "<TRACE_ENDPOINT>",
       "workspace": "<WORKSPACE>",
       "licenseKey": "<TRACE_LICENSE_KEY>"
     },
     "serviceNamePrefix": "autowonder-executor",
     "upstreamLink": { "enabled": true },
     "agents": { "qoder": { "captureMessageContent": false } },
     "otlpTrace": { "captureMessageContent": false, "debug": false }
   }
   ```

3. Apply changes to a running host collector with `loongsuite-pilot restart`.
   In containers, mount the protected configuration at runtime and install
   hooks before launching Qoder CLI.

For linked traces, use a Pilot collector and hooks with
[JSON task attribute support](https://github.com/alibaba/loongsuite-pilot/pull/771).
AutoWonder Runtime passes `TRACEPARENT` and `LOONGSUITE_PILOT_SPAN_ATTRIBUTES`
per dispatch through `AGENT_ENVIRONMENT_VARIABLES_V1`. Never set them globally.
