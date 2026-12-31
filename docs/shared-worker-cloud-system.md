# SHANZ Shared Worker Cloud System

Status: architecture baseline only; no production changes or worker assignments made.

## Goal

Let SHANZ TECH's worker profiles share a small number of cloud execution pools. A worker profile is an identity, role, department, permissions, and task context; it is not a dedicated server or an always-running process.

## Verified baseline (2027-01-01)

- Supabase project `shanz-ai` is healthy.
- `jarvis_workers`: 295 records; 14 currently marked active.
- `shanz_company_worker_tool_access`: 295 mappings; 295 have approved access and execution enabled. These are permission mappings, not proof that a tool is connected or runnable.
- Tool catalog: 40 records; 1 reports connected.
- Tool mappings by primary tool: Python 242 (13 active), Trivy 34 (1 active), Kali Linux 15 (0 active), Gemini API 4 (0 active).
- The Python, Trivy, Kali Linux, and Gemini API catalog entries report `not_connected`.
- `shanz_runner_agents`: 0 registered; `shanz_runner_jobs`: 0.
- Railway project `SHANZ Worker Runtime` has one live service, `shanz-python-worker-runtime`, with a successful latest deployment and no staged changes.
- Render currently lists no services.
- Firecracker microVM work exists separately in draft PR #3. It is not deployed; a suitable free/no-card KVM host and end-to-end isolation are not verified.

## Core architecture

1. **Worker Registry** — reads the existing worker identity, department, status, role, and tool-access mappings. Never interprets an approved mapping as a live connection.
2. **Capability Registry** — records each tool's connection state, runtime type, supported operations, limits, health evidence, and last verification.
3. **Task Queue** — stores approved tasks with worker code, tool code, operation, priority, deadline, approval reference, and idempotency key.
4. **Scheduler** — chooses a compatible healthy pool based on capability, permissions, resource limits, queue depth, and policy. It must not silently switch to an unapproved tool/provider.
5. **Execution Pools** — shared, separately isolated pools:
   - Python pool (first MVP candidate; current Railway service is the existing restricted Python runtime).
   - Web/Node pool (future, only after a verified runtime is available).
   - AI/API pool (provider calls only when credentials and provider health are verified).
   - Testing/scanning pool (Trivy first; security tools such as Kali require separate explicit scope and strong isolation).
6. **Result Store** — saves structured output, logs, artifact references, duration, resource usage, and failure reason.
7. **Founder Approval & Audit** — approval is checked at dispatch time for every gated operation. Every assignment, start, retry, provider fallback, result, and denial is auditable.

## Task lifecycle

`requested -> awaiting_approval (when required) -> queued -> leased -> running -> review -> completed`

Failure path: `running -> retry_wait -> queued` only for safe, idempotent operations within retry limits; otherwise `failed`. Approval rejection becomes `rejected`. Expired leases return to the queue only after confirming the prior execution is no longer running.

## Safety and reliability rules

- No worker receives a tool merely because a mapping exists; require a connected, health-verified adapter and a least-privilege operation allowlist.
- Keep worker identity separate from runtime identity. Runtime credentials belong to the pool, never to worker prompts or profiles.
- Isolate jobs from one another; enforce CPU, memory, time, process, file, network, and output limits.
- Deny network access by default for code execution. Allow only explicit destinations where a task needs them.
- Do not send secrets or unrestricted production credentials into job payloads.
- Use signed/short-lived job leases, replay protection, idempotency keys, and bounded retries.
- A provider failover is allowed only when the destination pool is verified compatible and the task's policy permits it.
- Keep Founder approval gates and audit records. Do not auto-approve privileged, destructive, security-sensitive, billing, or production actions.
- Do not create one cloud server per worker. Scale pool capacity only within verified free quotas and without assuming unlimited free capacity.

## Implementation phases

### Phase 0 — Inventory and contract (current)
- Reconcile worker profiles, primary/backup tool mappings, tool catalog state, runtime health, and provider limits.
- Define a common job/result contract and explicit capability states: proposed, not_connected, connected_unverified, healthy, degraded, disabled.

### Phase 1 — Python pool MVP
- Reuse the existing Railway Python runtime without changing its production deployment.
- Build/test a separate scheduler/adapter implementation in a feature branch.
- Add a dry-run mode that can explain routing decisions without executing jobs.
- Add a non-production integration test using a harmless bounded Python task.
- Do not enable arbitrary CPython or Firecracker until a suitable KVM host passes preflight and isolation acceptance tests.

### Phase 2 — Tool pools
- Add adapters only after each tool connection is independently verified.
- Start with Trivy and approved API tools; defer Kali until Founder-approved scope and isolated runtime exist.
- Add queue limits, concurrency limits, backpressure, health checks, and per-pool quotas.

### Phase 3 — Worker onboarding
- Onboard workers by required capability, not by provisioning a server.
- Activate a worker for execution only when its task, tool, permissions, model/API, and runtime are all ready.
- Provide clear blocked reasons when any dependency is missing.

### Phase 4 — Multi-provider resilience
- Evaluate free/no-card capacity provider by provider.
- Add compatible backup pools and failover only after real tests.
- Monitor quota ceilings and shut down idle capacity where supported.

## Acceptance criteria for the first usable milestone

- One Founder-authorized task can be submitted, queued, leased, executed in the Python pool, and returned with a traceable result.
- Unauthorized or unapproved tasks are denied before execution.
- Duplicate submissions do not execute twice.
- A failed/unhealthy pool produces a clear blocked/failed state; no fake Active status.
- No Supabase production schema, secrets, or live service deployment is changed as part of the feature-branch MVP.
