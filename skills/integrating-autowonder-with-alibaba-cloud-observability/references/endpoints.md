# Select the workspace and reporting networks

Use a dedicated Bash session in this skill's directory on the operator's
host with jq, Python 3.8+ and Alibaba Cloud CLI with CMS2 support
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
REGION=$(jq -er 'select(.cloudProfile == "auto-wonder") | .region |
  select(type == "string" and test("^[a-z][a-z0-9-]+$"))' "$MANIFEST")
account=$(aliyun --profile auto-wonder sts GetCallerIdentity --region "$REGION" |
  jq -er '.AccountId | strings | select(test("^[0-9]+$"))')
jq -e --arg id "$account" '(.accountUid | tostring) == $id' "$MANIFEST" >/dev/null ||
  { echo "Deployment account mismatch" >&2; exit 1; }
```

## Read-only discovery

If the CMS workspace is unknown, use the CLI directly to list candidates.

```bash
aliyun --profile auto-wonder cms2 workspace list --region "$REGION" -o json |
  jq -e 'select(.success == true) | .data |
    {workspaces: [.workspaces[] | {workspaceName, regionId}], nextToken}'
```

When `nextToken` is nonempty, repeat the list command with
`--next-token "$NEXT_TOKEN"` before the pipe, using the returned token.
Stop on repeated tokens or errors. Set `WORKSPACE` to the authorized
`workspaceName` in the manifest region. If ambiguous, present the candidates
for selection. The AutoWonder business workspace ID is separate.

Read the endpoint with `cms:GetServiceObservability` permission. The response
contains a **LicenseKey**. Always pipe it directly to the local configuration
generator. Never use debug logging, `tee` or a raw response file.
The example assumes private connectivity for the control plane and approved
public HTTPS access for the executor. Adjust both networks to the actual hosts.

```bash
aliyun --profile auto-wonder cms2 apm configuration get \
  --workspace "$WORKSPACE" --region "$REGION" -o json |
  python3 scripts/prepare.py --region "$REGION" --workspace "$WORKSPACE" \
    --java-network private --pilot-network public
```

Without `--output-dir`, `prepare.py` only prints a redacted preview.
It checks the returned workspace, region, service status and domain.
It makes no network requests.

| Successful JSON response | Destination |
| --- | --- |
| `data.regionId`, `data.workspace` | Must match the intended region and workspace. Java uses `ARMS_REGION_ID` and `-Darms.workspace`. Pilot uses `cms.workspace`. |
| `data.entryPointInfo.authToken` | Reporting LicenseKey for `ARMS_LICENSE_KEY` and Pilot `cms.licenseKey`. This is distinct from a cloud AccessKey and the Qoder login. |
| `data.entryPointInfo.project` | Pilot `cms.project` for trace routing. Do not substitute the deployment's log project. |
| `data.entryPointInfo.privateDomain` or `publicDomain` | Pilot HTTPS origin plus `/apm/trace/opentelemetry`. Pilot appends `/v1/traces` and sets `x-arms-license-key`, `x-arms-project` and `x-cms-workspace`. |

Use private access only where the reporting process can resolve and reach
the VPC endpoint. Confirm DNS, outbound access, proxy rules and certificate
validation from each host. Java's native agent selects its collectors by
region, workspace and network strategy. Do not set the Java collector to
the Pilot OTLP URL. For a custom domain or PrivateLink, verify the exact
approved endpoint, certificate and trace project before configuring manually.
`prepare.py` accepts standard Alibaba Cloud domains only, with no public fallback.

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

## Prepare protected files after approval

Set `ARTIFACTS` to the verified Java distribution directory described in
[installation](install.md). `prepare.py` inspects the Java service registration
and module class before writing either file. A missing module blocks staging.
Choose a trusted private parent outside the repository, synced directories
and deployment snapshot. Use a fresh child path (`prepare.py` creates it).
Both files contain the reporting credential. Keep the networks used in the
preview. Use `--control-name` and `--pilot-name` to override the defaults
`autowonder-control` and `autowonder-qoder`.

```bash
umask 077
private_root=$(mktemp -d)
aliyun --profile auto-wonder cms2 apm configuration get \
  --workspace "$WORKSPACE" --region "$REGION" -o json |
  python3 scripts/prepare.py --region "$REGION" --workspace "$WORKSPACE" \
    --java-network private --pilot-network public \
    --artifacts "$ARTIFACTS" --output-dir "$private_root/reporting"
```

`prepare.py` stages `control.env` and `pilot.patch.json` with mode 0600
in a mode 0700 directory. It never installs them or restarts services.
Deliver only the needed file to each destination using approved secret
transport. Do not pass contents through Cloud Assistant arguments, scripts,
responses or signed links in reports. Follow the deployment skill's private
transfer procedure and remove temporary objects after installation.
