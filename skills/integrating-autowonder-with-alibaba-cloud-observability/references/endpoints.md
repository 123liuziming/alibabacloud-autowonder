# Select the CloudMonitor workspace

Use the deployment account verified in [step 1](../SKILL.md#1-locate-both-ends).
Use Bash with jq and the CMS2 plugin on the operator host. Run the complete
pipelines with CLI debug off. Keep cloud credentials off the executor.

```bash
set +x
set -euo pipefail
source ../deploying-autowonder-on-alibaba-cloud/scripts/lib.sh
clear_alicloud_credentials
aliyun --profile auto-wonder cms2 workspace list -o json |
  jq -e 'select(.success == true) | .data |
    {workspaces: [.workspaces[] | {workspaceName, regionId}], nextToken}'
```

Follow pagination with `--next-token "$NEXT_TOKEN"` as needed. Set `WORKSPACE`
and `CMS_REGION` from the selected row's `workspaceName` and `regionId`.
The CMS region can differ from the ECS deployment region.

```bash
aliyun --profile auto-wonder cms2 apm configuration get \
  --workspace "${WORKSPACE:?}" --region "${CMS_REGION:?}" -o json |
  jq -e 'select(.success == true) | .data | {workspace, regionId, status,
    endpoints: (.entryPointInfo | {privateDomain, publicDomain})}'
```

Confirm the workspace, region and `Running` status. The query requires
`cms:GetServiceObservability`. If CMS2 is unavailable, follow the
[Java onboarding guide](https://help.aliyun.com/zh/cms/cloudmonitor-2-0/manually-install-agent-for-java-applications)
in the same workspace. Obtain approval before enabling a billable service.

- **Java** — Use the private route (`INTRANET`) when reachable or an approved
  public route (`PUBLIC`). For installation, transfer `data.entryPointInfo.authToken`
  from the full response directly into the protected `ARMS_LICENSE_KEY` setting.
  Never print the raw response or the key.
- **Pilot** — Use the [AI Coding Agent installation command](install.md#executor-running-qoder-cli)
  generated for this workspace and the executor's network. CMS supplies the
  Trace endpoint and credentials.
