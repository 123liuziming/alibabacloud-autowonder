---
name: integrating-autowonder-with-alibaba-cloud-observability
description: Configure CloudMonitor 2.0 (CMS / AgentLoop) trace endpoints and probes for the AutoWonder control plane, Qoder CLI, or both. Use for AutoWonder 可观测接入、探针安装、上报点查询和链路串联.
---

# Trace AutoWonder tasks in CloudMonitor 2.0

Use the [CMS reporting settings](references/endpoints.md) for the requested
component. For a shared trace, use the same CMS workspace, distinct service
names and a network route reachable from each process.

| Component | Probe and installation | Reporting settings |
| --- | --- | --- |
| AutoWonder control-plane JVM | [Java agent `5.3.0-autowonder`](references/install.md#control-plane-jvm) | Workspace, CMS region, LicenseKey and network strategy |
| Executor running Qoder CLI | [LoongSuite Pilot and Qoder hooks](references/install.md#qoder-cli) | AI Coding Agent Trace endpoint, workspace and LicenseKey |

For endpoint queries, return only non-secret routing details. Check ingestion
only on request, using normal task traffic in CMS.
