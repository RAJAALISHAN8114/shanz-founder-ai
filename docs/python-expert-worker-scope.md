# SHANZ TECH — Python Expert Worker Scope

Status: design baseline committed on a feature branch. This document does not deploy code, change Supabase, or modify production services.

## 1. Purpose

Python is a specialist capability, not a universal tool assigned to every worker. Only workers whose approved job description requires Python receive Python access. Each specialist keeps a clear role and does not share a generic execution identity or mutable workspace with another worker.

## 2. Python specialist roles

| Role | Responsibility | Typical deliverables |
|---|---|---|
| Python Application Developer | Build Python application logic and reusable modules | Reviewed source code, modules |
| Python Backend/API Developer | Implement backend routes, validation, service integration | API handlers, API documentation |
| Python Automation Engineer | Automate approved repeatable workflows | Scripts, scheduled-job definitions |
| Python QA/Test Engineer | Design and run automated tests | Test suites, test reports |
| Python Repair/Maintenance Engineer | Diagnose and fix Python defects | Minimal patches, root-cause reports |
| Python Data/AI Integration Engineer | Data processing and approved model/API integrations | Pipelines, adapters, evaluation scripts |

A worker may hold more than one responsibility only when the Founder-approved job profile explicitly says so. Do not assign all roles to every Python worker.

## 3. Individual expert worker contract

Every Python specialist must have:
- A unique company worker ID (SHA-****) and a distinct execution identity.
- A declared role, allowed task types, and explicit out-of-scope actions.
- An individual workspace with access controls; no shared writable workspace by default.
- A role-specific allowlist of libraries, commands, network destinations, and data sources.
- Separate job history, logs, outputs, and audit attribution.
- Resource limits (CPU, memory, runtime, source size, output size, concurrency).
- Reporting to the relevant department hierarchy.
- Founder approval before production changes, credential access, destructive actions, or changes to security boundaries.

Individual workspace and identity are logical isolation requirements. They do not imply one physical server/VM per worker. A dedicated runtime is required only where workload or security review justifies it.

## 4. Tool boundaries

Python specialists use Python and only the approved supporting tools needed for their role. They do not automatically receive Kali, Trivy, GitHub write access, production database access, shell access, or unrestricted internet access. Those are separate permissions and must be independently approved.

## 5. Current verified runtime baseline

The existing Railway service is named `shanz-python-worker-runtime`. Its current `runtime/python/app.py` describes a restricted AST interpreter:
- It does not pass submitted source to host `eval()` or `exec()`.
- Imports, filesystem, process, socket, reflection, and attribute access are not available in the interpreter.
- It enforces source, AST, step, loop, output, time, and concurrency limits.
- It is not a disposable VM/kernel boundary and is not arbitrary full-CPython execution.
- It currently has a service-level execution path; individual worker identity/workspace isolation is not yet implemented or verified.

The Firecracker microVM implementation is a separate draft proposal and is not deployed. Do not claim full CPython microVM isolation is live.

## 6. Implementation sequence and acceptance gates

1. **Role registry:** record each Python worker's role, scope, department, and SHA ID.
2. **Identity enforcement:** require a verified worker execution identity on every job; reject missing, unknown, disabled, or mismatched identities.
3. **Workspace isolation:** create per-worker workspace boundaries and ensure one worker cannot read or write another worker's files or job state.
4. **Tool policy:** enforce per-role tool/library/network allowlists server-side, not merely in the UI.
5. **Execution isolation:** retain the restricted interpreter for low-risk tasks until a supported disposable CPython isolation host is available and tested. Never silently fall back from a stronger isolation mode to a weaker one.
6. **Audit and reporting:** attribute every run to worker ID, task ID, policy version, runtime mode, outcome, and duration without logging secrets or submitted source.
7. **Consolidated verification:** test cross-worker access denial, identity spoofing, policy enforcement, resource limits, job isolation, and failure handling in one consolidated test run.

A gate is complete only when its implementation and verification evidence exist. A database permission mapping or UI label alone is not proof of a working runtime.

## 7. Explicitly out of scope

- No shared worker execution pool.
- No one-physical-server-per-worker promise.
- No production deployment, Supabase schema/data change, credential change, or secret creation in this phase.
- No automatic access to security tools or production systems.
- No ZIP packaging before Founder review and explicit approval.

## 8. Completion definition

Python scope is considered fully implemented only when all seven implementation gates above pass and each worker's runtime identity, workspace boundary, role policy, and audit trail are verified. Until then, report the relevant parts as designed, in progress, or not implemented—never as active merely because a mapping exists.
