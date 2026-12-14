# Select the workspace and reporting networks

Use the verified deployment manifest and the deployment skill's dedicated
`auto-wonder` profile. Run the POSIX helper on the operator's host with
Bash, Python 3.8+, jq and an Alibaba Cloud CLI with `cms2` support
(check `aliyun cms2 apm configuration get --help`). The helper reuses the
deployment library, clears ambient credentials, checks STS account identity
against `accountUid`, and pins the manifest region. If authentication fails,
repeat the deployment skill's bootstrap for that profile. Do not switch to
the default profile. No cloud operator credentials belong on the executor.

## Read-only discovery

From this skill's directory set `MANIFEST` to the absolute path returned
by the restore step. When the CMS workspace is unknown, list the regional
candidates. Choose the authorized `workspaceName` (not the display name).
If ambiguous, present the names for selection. A deployed AutoWonder
business workspace and a CMS workspace are different resources.

```bash
bash scripts/cms.sh "$MANIFEST" list
```

Set `WORKSPACE` to the selected CMS name. For an ECS control plane with
private connectivity and a remote workstation with approved public HTTPS
access, use the following. Omit `--output-dir` for discovery.

```bash
bash scripts/cms.sh "$MANIFEST" prepare "$WORKSPACE" \
  --java-network private --pilot-network public
```

The helper lists with `aliyun cms2 workspace list` and retrieves
`aliyun cms2 apm configuration get` using the same profile and region.
The latter needs `cms:GetServiceObservability`. It returns a **secret**.
Never invoke it unfiltered in a terminal, enable CLI debug or pipe it to
`tee`. If an approved workflow has already captured the JSON response,
pipe it directly to `python3 scripts/prepare.py --region REGION --workspace
NAME --java-network private --pilot-network private`.
No raw response file is needed.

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
The helper accepts standard Alibaba Cloud domains only, with no public fallback.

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
`aliyun cms2 apm configuration create` with the verified profile, region and
workspace. Recheck until `Running` with a bounded wait (for example six
checks ten seconds apart). If still pending, report it. Do not create a
replacement workspace or treat an empty endpoint as success.

## Prepare protected files after approval

Set `ARTIFACTS` to the verified Java distribution directory described in
[installation](install.md). The helper inspects the Java service registration
and module class before writing either file. A missing module blocks staging.
Choose a trusted private parent outside the repository, synced directories
and deployment snapshot. Use a fresh child path (the helper creates it).
Both files contain the reporting credential. The optional name flags override
`autowonder-control` and `autowonder-qoder`.

```bash
umask 077
private_root=$(mktemp -d)
bash scripts/cms.sh "$MANIFEST" prepare "$WORKSPACE" \
  --java-network private --pilot-network public \
  --artifacts "$ARTIFACTS" --control-name autowonder-control --pilot-name autowonder-qoder \
  --output-dir "$private_root/reporting"
```

The helper stages `control.env` and `pilot.patch.json` with mode 0600
in a mode 0700 directory. It never installs them or restarts services.
Deliver only the needed file to each destination using approved secret
transport. Do not pass contents through Cloud Assistant arguments, scripts,
responses or signed links in reports. Follow the deployment skill's private
transfer procedure and remove temporary objects after installation.
