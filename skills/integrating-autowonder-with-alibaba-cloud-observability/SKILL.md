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
- Record the running versions, effective systemd unit,
  existing Pilot outputs, hooks, data directory and update policy. Inspect
  sensitive configuration locally and report only presence and conflicts.

## 2. Get the CMS reporting settings

[Select the CMS workspace](references/endpoints.md) and use it for both
services. Choose a reachable reporting route for each host independently.

- **Executor** — Follow the [CloudMonitor 2.0 AI Coding Agent guide](https://help.aliyun.com/zh/cms/cloudmonitor-2-0/ai-application-access-ai-coding-agent/)
  to install LoongSuite Pilot for Qoder CLI using the console-generated command.
- **Control plane** — Use [Java agent `5.3.0-autowonder`](https://arms-apm-cn-beijing.oss-cn-beijing.aliyuncs.com/5.3.0-autowonder/ArmsAgent.zip)
  with built-in dispatch tracing. If the package is unavailable, report the
  missing version before making changes. The download region is independent
  of the CMS workspace region.

## 3. Apply only the approved changes

Summarize affected machines, service names, network paths, package sources,
data collected, any restart or downtime, potential ingestion charges
and rollback plan. Obtain the operator's authorization for outstanding changes
before applying them. Coordinate with active dispatches. Never start an
upgrade, create a workspace, enable paid services or run a model task solely
because a plan was requested.

Follow [Installation and rollback](references/install.md).
Use the existing deployment's Cloud Assistant and secret distribution procedures
for ECS. Install or upgrade Pilot and its hooks under the executor identity
before enabling the Java agent. Apply a canary first, then each remaining
node individually.
Keep credentials and generated commands out of Git, manifests, shell history,
Cloud Assistant content/output and reports. Preserve existing agents and settings.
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
  `invoke_agent qoder-cli` and model/tool calls when present.
- Verify task attributes separately on both sides. For a work item,
  `gen_ai.task.id` identifies the dispatch and `gen_ai.task.main_task.id` the
  work item. Check `gen_ai.task.reference_task_ids` on an explicit handoff.
  If only the CLI attributes are missing, check the installed Pilot hooks'
  [JSON support](references/install.md#executor-running-qoder-cli).
- On retries, use `autowonder.dispatch.id` to pick the successful attempt.
  If CLI spans are missing, check the executor's Pilot process and Qoder Stop
  hook. If traces split, check upstream linking and the presence of
  `TRACEPARENT` and `LOONGSUITE_PILOT_SPAN_ATTRIBUTES` on that assignment.
  Never print their values.

Report component versions, rollout scope, CMS region/workspace,
service names, sanitized task identifiers, evidence or precise missing checks,
rollback location and outstanding gaps. Remove short-lived staging materials
after distribution. Keep only approved protected backups. Do not include
credentials, raw prompts, transcripts or signed URLs in the report.
