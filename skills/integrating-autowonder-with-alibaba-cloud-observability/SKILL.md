---
name: integrating-autowonder-with-alibaba-cloud-observability
description: Integrate an existing AutoWonder deployment with CloudMonitor 2.0 (CMS / AgentLoop) using the Java agent and LoongSuite Pilot for Qoder CLI. Use for AutoWonder 可观测接入、接入点查询和链路串联.
---

# Trace AutoWonder tasks in CloudMonitor 2.0

1. [Restore the deployment manifest](../deploying-autowonder-on-alibaba-cloud/SKILL.md#cloud-operations-state)
   with the `auto-wonder` profile. [Select the CMS workspace](references/endpoints.md)
   for both services. Continue only for installation or rollback.
2. Identify the control-plane JVMs and the executors that launch Qoder CLI.
   From the deployment skill directory, verify ECS targets with
   `bash scripts/verify-deployment-targets.sh --manifest MANIFEST` on POSIX.
   Confirm the rollout scope, restart impact and any new charges before changes.
3. For installation, [set up LoongSuite Pilot](references/install.md#executor-running-qoder-cli)
   on the executors first, then [Java agent `5.3.0-autowonder`](references/install.md#control-plane-on-ecs)
   on the control plane. For a [rollback](references/install.md#rollback),
   restore the prior observability configuration.

Check ingestion only on request. Look for new data from normal traffic in CMS.
