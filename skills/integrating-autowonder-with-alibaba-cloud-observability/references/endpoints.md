# Select the CloudMonitor workspace

Run these Bash commands from the observability skill directory on the operator
host. Use jq and disable CLI debug output. Keep cloud credentials off the executor.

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
`cms:GetServiceObservability`. If the CMS2 plugin is unavailable, use the
[Java onboarding guide](https://help.aliyun.com/zh/cms/cloudmonitor-2-0/manually-install-agent-for-java-applications)
to find the same settings in the console.

For Java, choose `INTRANET` when reachable or an approved `PUBLIC` route.
At install time, pass `data.entryPointInfo.authToken` directly to the protected
`ARMS_LICENSE_KEY` setting. Never print the full response.
