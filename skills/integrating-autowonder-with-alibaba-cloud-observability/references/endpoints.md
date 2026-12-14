# Select the workspace and reporting networks

Use a dedicated Bash session in this skill's directory on the operator's
host with jq and Alibaba Cloud CLI with CMS2 support
(check `aliyun cms2 apm configuration get --help`).
No cloud operator credentials belong on the executor.

## Check the deployment account

Set `MANIFEST` to the absolute path of the restored deployment manifest.
Clear ambient credentials with the deployment library and check the account
before querying CMS. Put the global `--profile auto-wonder` **before** `cms2`
so the CLI selects the deployment profile before invoking the plugin.
If authentication fails, repeat the deployment skill's bootstrap for that
profile. Stop on any mismatch.

```bash
set +x
set -euo pipefail
source ../deploying-autowonder-on-alibaba-cloud/scripts/lib.sh
clear_alicloud_credentials
DEPLOY_REGION=$(jq -er 'select(.cloudProfile == "auto-wonder") | .region |
  select(type == "string" and test("^[a-z][a-z0-9-]+$"))' "$MANIFEST")
account=$(aliyun --profile auto-wonder sts GetCallerIdentity --region "$DEPLOY_REGION" |
  jq -er '.AccountId | strings | select(test("^[0-9]+$"))')
jq -e --arg id "$account" '(.accountUid | tostring) == $id' "$MANIFEST" >/dev/null ||
  { echo "Deployment account mismatch" >&2; exit 1; }
```

## Read-only discovery

Use the authorized CMS workspace and its own region. If either is unknown,
list candidates without filtering by the deployment region. For a known
workspace name, add `--workspace-list "$WORKSPACE"` to narrow the query.

```bash
aliyun --profile auto-wonder cms2 workspace list -o json |
  jq -e 'select(.success == true) | .data |
    {workspaces: [.workspaces[] | {workspaceName, regionId}], nextToken}'
```

When `nextToken` is nonempty, repeat the list command with
`--next-token "$NEXT_TOKEN"` before the pipe, using the returned token.
Stop on repeated tokens or errors. From the selected row set `WORKSPACE`
to `workspaceName` and `CMS_REGION` to `regionId`. If ambiguous, present the
candidates for selection. Keep the AutoWonder business workspace ID and
`DEPLOY_REGION` separate from the CMS settings.

For a discovery-only request, use `cms:GetServiceObservability` permission
to show just the routing details. The full response includes a LicenseKey.
Run the entire pipeline, with shell tracing and CLI debug disabled.

```bash
aliyun --profile auto-wonder cms2 apm configuration get \
  --workspace "${WORKSPACE:?}" --region "${CMS_REGION:?}" -o json |
  jq -e '.data | {workspace, regionId, status,
    endpoints: (.entryPointInfo | {project, privateDomain, publicDomain})}'
```

| Successful JSON response | Destination |
| --- | --- |
| `data.regionId`, `data.workspace` | Java uses `ARMS_REGION_ID` and `-Darms.workspace`. Pilot uses `cms.workspace`. |
| `data.entryPointInfo.authToken` | Reporting LicenseKey for `ARMS_LICENSE_KEY` and Pilot `cms.licenseKey`. This is distinct from a cloud AccessKey and the Qoder login. |
| `data.entryPointInfo.project` | Pilot `cms.project` for trace routing. Do not substitute the deployment's log project. |
| `data.entryPointInfo.privateDomain` or `publicDomain` | Pilot HTTPS origin plus `/apm/trace/opentelemetry`. Pilot appends `/v1/traces` and sets `x-arms-license-key`, `x-arms-project` and `x-cms-workspace`. |

The Java agent selects its collector from the workspace, region and network
strategy. Pilot uses the domain returned by CMS. Only the HTTPS scheme and
OTLP path are common to standard CMS endpoints.

**Console path.** In CloudMonitor 2.0 select the intended workspace and open
application monitoring's application onboarding page. Select Java or AI
Coding Agent as appropriate and use the generated connection information.
Use this path on Windows or when the CLI lacks `cms2`. Retain the same
account and region checks. Enter credentials into the protected destination
directly. See the [Java](https://help.aliyun.com/zh/cms/cloudmonitor-2-0/manually-install-agent-for-java-applications)
and [AI Coding Agent](https://help.aliyun.com/zh/cms/cloudmonitor-2-0/ai-application-access-ai-coding-agent/)
guides.

**Missing service.** A permission error requires an authorized role.
If the workspace has no initialized service observability instance, explain
billing and obtain authorization before enabling it in the console or via
`aliyun --profile auto-wonder cms2 apm configuration create` with the verified profile, region and
workspace. Recheck until `Running` with a bounded wait (for example six
checks ten seconds apart). If still pending, report it. Do not create a
replacement workspace or treat an empty endpoint as success.

## Write both configurations after approval

Determine each host's route to the selected workspace using its VPC
connectivity and egress policy. Set these variables in the same Bash session
for the hosts being configured. Repeat for executors with different routes.

| Variable | Private route to CMS | Approved public HTTPS route |
| --- | --- | --- |
| `JAVA_NETWORK` on the control plane | `INTRANET` | `PUBLIC` |
| `PILOT_DOMAIN_FIELD` for the executor | `privateDomain` | `publicDomain` |

Use the private route when available. If the route is unclear, resolve it
before writing files. Never fall back to public access automatically.
Keep the response local to the shell, outside Git and logs. Adapt the example
service names and paths to the deployment. Preserve existing JVM options
and shared Pilot settings as described in [installation](install.md).

```bash
set +x
set -euo pipefail
case "$JAVA_NETWORK" in INTRANET|PUBLIC) ;; *) exit 1 ;; esac
case "$PILOT_DOMAIN_FIELD" in privateDomain|publicDomain) ;; *) exit 1 ;; esac
umask 077
aw_cms=$(aliyun --profile auto-wonder cms2 apm configuration get \
  --workspace "${WORKSPACE:?}" --region "${CMS_REGION:?}" -o json |
  jq -ce --arg field "$PILOT_DOMAIN_FIELD" '.data |
    select(.entryPointInfo.authToken | strings | length > 0) |
    .pilotDomain = (.entryPointInfo[$field] | strings | select(length > 0))')
private_root=$(mktemp -d)

jq -r '"ARMS_LICENSE_KEY=\(.entryPointInfo.authToken | @json)",
       "ARMS_REGION_ID=\(.regionId)"' <<<"$aw_cms" >"$private_root/control.env"
cat >>"$private_root/control.env" <<EOF
ARMS_APP_NAME=autowonder-control
JAVA_TOOL_OPTIONS="-javaagent:/opt/autowonder-observability/agent/aliyun-java-agent.jar \
  -Dotel.javaagent.extensions=/opt/autowonder-observability/autowonder.jar \
  -Dotel.instrumentation.autowonder.enabled=true \
  -Darms.workspace=$WORKSPACE \
  -Dprofiler.network.strategy=$JAVA_NETWORK \
  -Dapsara.apm.collector.secure_transport_enabled=true \
  -Dapsara.apm.collector.force_use_one_endpoint=true"
EOF

jq -e '{
  serviceName: "autowonder-qoder", collectTrace: true, collectLog: false,
  cms: {workspace, project: .entryPointInfo.project, licenseKey: .entryPointInfo.authToken,
        endpoint: ("https://" + .pilotDomain + "/apm/trace/opentelemetry")},
  upstreamLink: {enabled: true},
  otlpTrace: {captureMessageContent: false, debug: false},
  agents: {qoder: {enabled: true, captureMessageContent: false},
           "qoder-cli": {captureMessageContent: false}}
}' <<<"$aw_cms" >"$private_root/pilot.patch.json"
unset aw_cms
printf 'Private configuration directory: %s\n' "$private_root"
```

Deliver `control.env` to the control plane and `pilot.patch.json` to the
executor using the deployment skill's protected transfer procedure.
Keep both files private (0600). Remove temporary copies after installation.
Do not include their contents in Cloud Assistant arguments, output or reports.
