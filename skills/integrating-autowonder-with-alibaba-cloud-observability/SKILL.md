---
name: integrating-autowonder-with-alibaba-cloud-observability
description: Integrate an existing AutoWonder deployment with Alibaba CloudMonitor 2.0 (CMS / AgentLoop). Discover the reporting endpoint, instrument the Java control plane and executor-side Qoder CLI with LoongSuite Pilot, verify task traces or roll back. Use for AutoWonder 可观测接入、探针安装、接入点查询和链路串联.
---

# Integrate AutoWonder with Alibaba Cloud observability

Start from the environment created by the [deployment skill](../deploying-autowonder-on-alibaba-cloud/SKILL.md).
Resolve paths from this file. An operator may ask for a plan, endpoint discovery,
installation, verification, or rollback. Keep a read-only request read-only.
This workflow adds telemetry to an existing deployment. Leave application code,
Terraform, database schema, business SLS settings and executor credentials alone.

## 1. Locate both ends

- Follow the deployment skill's **Cloud Operations State** and safety rules.
  Keep the two skills side by side in the repository. From the deployment
  skill directory run `bash scripts/bootstrap-control-host.sh --region REGION`
  and `python3 scripts/operations-store.py resolve --project-root WORKSPACE`
  (here WORKSPACE is the local project directory). Use its native bootstrap
  on Windows. Select the intended deployment if several match. Use the
  restored manifest and verify its account, region, deployment ID and ECS
  targets against live state, including
  `bash scripts/verify-deployment-targets.sh --manifest MANIFEST` on POSIX.
  A missing local manifest, denied access or pending deployment is not a reason
  to create resources, switch accounts or deploy from a stale cache.
- Identify each control-plane JVM and the **actual host, OS user, HOME and
  Qoder config directory** of the executor that launches the CLI. The executor
  may be a workstation or container outside the ECS VPC. Installing Pilot only
  on the operator's laptop misses those calls.
- Record the running versions, any Java agents, the effective systemd unit,
  existing Pilot outputs, hooks, data directory and update policy. Inspect
  sensitive configuration locally and report only presence and conflicts.
  Check network reachability from each reporting host separately.

## 2. Resolve the endpoint and prepare the full installation

Install the Java agent with AutoWonder dispatch tracing **and** LoongSuite
Pilot with Qoder CLI tracing as one integration. Do not ask which component
to install. Check the Runtime advertises `AGENT_ENVIRONMENT_VARIABLES_V1`
and Pilot supports `LOONGSUITE_PILOT_TASK_CONTEXT` and upstream linking.
[Pilot PR #771](https://github.com/alibaba/loongsuite-pilot/pull/771) is
the public reference for the task attributes and native startup spans.
Check actual packages before changing either host. The local generator detects the
AutoWonder Java module and includes its extension only if needed.
If a required artifact is unavailable, name it, finish independent discovery
and report the installation blocked. Never silently reduce coverage.

Use [CMS discovery and credential handling](references/endpoints.md).
Prefer the existing CMS workspace selected for this deployment. The application's
SLS log project does not identify the CMS trace project. Use Alibaba Cloud CLI directly
with `aliyun --profile auto-wonder cms2 workspace list` and
`aliyun --profile auto-wonder cms2 apm configuration get` as shown in the
linked commands. Always pipe the latter into `scripts/prepare.py`. It only
renders a redacted preview unless a private output directory is specified.

## 3. Apply only the approved changes

Summarize affected machines, service names, network paths, package sources and
hashes, data collected, any restart or downtime, potential ingestion charges
and rollback plan. Obtain the operator's authorization for outstanding changes
before applying them. Coordinate with active dispatches. Never start an
upgrade, create a workspace, enable paid services or run a model task solely
because a plan was requested.

Follow [Installation and rollback](references/install.md).
Use the existing deployment's Cloud Assistant and secret distribution procedures
for ECS. Install Pilot under the executor identity. Apply a canary first, then each remaining node individually.
Keep credentials out of Git, manifests, shell history, process arguments,
Cloud Assistant content/output and evidence. Preserve existing agents and settings.
Use distinct service names for the control plane and CLI in one workspace.

## 4. Verify the result

Use a new authorized, non-sensitive work item on the selected executor, or
observe the next normal assignment. Record the time window, tenant, work item,
dispatch and executor IDs. Check the business result separately from tracing.
Allow for Pilot ingestion and export. In **CloudMonitor 2.0 → workspace →
application monitoring → trace search**, filter by service and time. Open the
trace and compare raw span IDs and attributes.

- Find the successful `autowonder.dispatch` and the CLI
  `enter_ai_application_system` on the **same trace ID**. The CLI entry's
  parent span ID must equal the successful dispatch span ID. Check
  `invoke_agent qoder-cli`, model/tool calls when present and matching
  `gen_ai.task.id`. A green health endpoint or identical task IDs alone do
  not prove trace continuity.
- [Trace interpretation and troubleshooting](references/verify.md) covers
  queue retries, startup intervals, missing hooks and split traces.

Report component versions and hashes, rollout scope, CMS region/workspace,
service names, sanitized task identifiers, evidence or precise missing checks,
rollback location and outstanding gaps. Remove short-lived staging materials
after distribution. Keep only approved protected backups. Do not include
credentials, raw prompts, transcripts or signed URLs in the report.
