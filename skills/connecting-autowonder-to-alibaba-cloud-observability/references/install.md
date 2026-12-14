# Install and roll back

## Prepare both packages before rollout

Acquire the Java agent distribution, the compatible AutoWonder instrumentation
and the matching Pilot package from approved release channels. Verify pinned
versions, integrity and Runtime support first. The generic downloads may lag
the AutoWonder integration. Do not run unreviewed PR code on production data.
Set `ARTIFACTS` to a private staging directory with the Java distribution
under `agent/` and any companion JAR at `autowonder.jar`. The helper reads
these archives without executing them. Use the same hashes for the rollout.

## Control plane on ECS

The standard [systemd unit](../../deploying-autowonder-on-alibaba-cloud/assets/systemd/autowonder.service)
runs as `autowonder`, loads `/etc/autowonder/autowonder.env` and executes
`/opt/autowonder/runtime/bin/java -jar /opt/autowonder/current/auto-wonder.jar`.
Verify the live unit and any overrides first. Keep additions outside the
release symlink and the deployment-owned environment file. If the service
is managed differently, apply equivalent settings through its owner.

1. Use the [Java onboarding guide](https://help.aliyun.com/zh/cms/cloudmonitor-2-0/manually-install-agent-for-java-applications)
   or the workspace's installation wizard for the approved Java 21 compatible
   agent distribution. Verify its source, version and expected digest. On a
   private ECS host use the approved regional intranet download or artifact
   delivery mechanism. Keep the full distribution together. The helper assumes
   its root is `/opt/autowonder-observability/agent` and its entry JAR is
   `aliyun-java-agent.jar`. Adapt the protected file to the actual entry path.
   Do not add a second agent if ARMS or OpenTelemetry already instruments the JVM.
2. The generated configuration always enables
   `-Dotel.instrumentation.autowonder.enabled=true`. If `extensionRequired` is
   true, install the verified companion at
   `/opt/autowonder-observability/autowonder.jar`. The helper sets
   `-Dotel.javaagent.extensions` automatically. Avoid loading the same module
   twice. Keep code root-owned and readable by the service account. Respect
   `ProtectSystem=strict` and `ProtectHome=true`. Route agent logs to an
   approved writable directory under `/var/lib/autowonder` using the chosen
   version's logging configuration. Verify log rotation and free space.
3. Back up only the files being changed, retaining owner, mode and absence.
   Review `control.env` on the target through protected tooling. Merge any
   existing `JAVA_TOOL_OPTIONS`, extension list, resource attributes and agent
   flags before proceeding. systemd does not expand shell references inside
   EnvironmentFile values. Never put a LicenseKey into JVM options (the JVM
   can echo them). Verify that this agent supports `ARMS_LICENSE_KEY`,
   `ARMS_REGION_ID`, `ARMS_APP_NAME` and the generated workspace, HTTPS and
   network flags. Use the selected version's documented equivalents if needed.
4. Transfer the reviewed file to `/etc/autowonder/observability.env` as
   root:root 0600. Use a dedicated drop-in at
   `/etc/systemd/system/autowonder.service.d/90-observability.conf`.
   Never source the systemd file in a shell. No application rebuild is required.

```ini
[Service]
EnvironmentFile=/etc/autowonder/observability.env
```

5. Use the deployment skill's [rolling procedure](../../deploying-autowonder-on-alibaba-cloud/references/upgrade-runbook.md)
   for traffic drain and re-entry. On the selected node, run via Cloud Assistant
   and require terminal success. Allow a bounded startup interval. Stop on
   failure and restore the canary before touching another node.

```bash
set -eu
systemctl daemon-reload
systemctl restart autowonder.service
systemctl is-active --quiet autowonder.service
for attempt in $(seq 1 30); do
  if [ "$(curl -fsS --max-time 3 http://127.0.0.1:7001/checkpreload.htm)" = success ]; then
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

## Executor running Qoder CLI

Use the executor's OS identity and data directory. First check
`qodercli --version` and the login status without exposing the identity.
Do not install Pilot with sudo under a different HOME. If an existing
collector serves other agents, keep its other destinations, agent policies,
service naming and log collection. Inventory environment overrides and
any generic OTLP destination to avoid duplicate exports.

For a **new** Linux/macOS executor, obtain the [public installer](https://github.com/alibaba/loongsuite-pilot/blob/main/docs/zh-CN/installation.md)
from the official release channel. Download into a private directory and
verify the package before executing it. Use an approved version that
supports the requested coverage. The following assumes a verified installer
supporting `--no-start` and an explicitly selected published version.

```bash
bash "$installer" install --version "$pilot_version" --agents qoder \
  --collect-log false --collect-trace true --no-start
```

For an approved pre-release, pin its immutable revision. The public Pilot
repository supports `npm ci`, `npm run build` and
`bash deploy/package-opensource.sh --skip-build -o /absolute/path/pilot.tar.gz`.
Build on an isolated host with the project's Node version. For a reviewed
pre-release, fetch the public [Pilot change](https://github.com/alibaba/loongsuite-pilot/pull/771)
into a clean checkout, verify its commit against the approved hash, then
build that exact commit. Verify the archive
includes the matching hooks and collector, including
`assets/hooks/shared/task-context.mjs`, `assets/hooks/shared/qoder-startup.mjs`
and `dist/index.js` for the reference build. Confirm the installed files
match after activation. Use the corresponding installer
with `--package-url` pointing at a verified private distribution instead of
`--version`. Never put a signed URL or key in installer arguments. For
Windows or containers, follow the [platform instructions](https://help.aliyun.com/zh/cms/cloudmonitor-2-0/ai-application-access-ai-coding-agent/)
with equivalent settings. Persist the data directory and hooks across restarts.

For a dedicated Qoder user, securely copy `pilot.patch.json` to the executor.
Set `patch` to that file and `config` to the effective Pilot configuration,
normally `$HOME/.loongsuite-pilot/config.json`. Stop the collector before
editing, preserve a protected backup and merge rather than replacing the
entire configuration. Review changes to shared settings first. The following
example assumes a regular existing file owned by this user, with no previous
CMS or generic OTLP destination.

```bash
set -eu
umask 077
test -f "$config" && test ! -L "$config" || exit 1
jq -e 'type == "object" and (.cms.endpoint // "") == "" and (.otlpTrace.endpoint // "") == ""' "$config" >/dev/null
backup=$(mktemp "$config.backup.XXXXXXXX")
cp "$config" "$backup"
next=$(mktemp "$config.next.XXXXXXXX")
trap 'rm -f "$next"' EXIT
jq -s '.[0] * .[1]' "$config" "$patch" >"$next"
mv "$next" "$config"
loongsuite-pilot start
loongsuite-pilot status
```

The patch sets `collectTrace`, explicitly supplies the trace project and
disables message content and debug output. It sets `collectLog=false`
for this dedicated user. For an existing shared collector merge only the
approved fields and preserve unrelated settings. A user-level `serviceName`
applies to all agents. Check inherited `LOONGSUITE_PILOT_*` overrides.
Keep `upstreamLink.enabled=true` for linked traces. Confirm that the
effective Qoder settings contain the Pilot Stop hook, including when Runtime
uses an isolated `QODER_CONFIG_DIR`. Reopen a fresh CLI session.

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
