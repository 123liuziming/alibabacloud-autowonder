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

Use the [local LoongSuite Pilot guide](loongsuite-pilot.md) for installation,
CMS settings, Qoder hooks and trace checks on the executor.
