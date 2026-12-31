# SHANZ Cloud Worker Runtime

## Python primary runtime

Railway hosts the Python API service. The service authenticates each job against
Supabase Auth and accepts only a bounded operation allowlist. It does not run
submitted source with `eval`, `exec`, a shell, or the host Python interpreter.

### Python execution sandbox

The `python.execute` operation uses a small AST interpreter. It supports a
safe subset of Python expressions, variables, arithmetic, comparisons,
conditionals, bounded loops, collections, and `print`. Imports, attribute
access, file and network access, subprocesses, reflection, classes, and
unapproved function calls are rejected.

Default job limits:

| Limit | Value |
|---|---:|
| Source size | 4 KiB |
| Request body | 8 KiB |
| AST nodes | 256 |
| Interpreter steps | 20,000 |
| Wall-clock timeout | 2 seconds |
| Loop items / iterations | 1,000 |
| Captured stdout | 16 KiB |
| Concurrent jobs | 2 |
| Railway container memory | 250 MB |
| Railway container CPU | 0.25 vCPU |

Jobs that exceed a limit fail closed. Output is returned as JSON with
`stdout`, `output_truncated`, step count, and permitted variables.

### Audit logs

The runtime emits structured JSON events to standard output:
`job_started`, `job_finished`, `job_rejected`, and `job_denied`.
Each event includes a request ID, Founder identity where authenticated,
operation, status, duration, and a SHA-256 code fingerprint when source is
submitted. Source code, request bodies, user values, and access tokens are not
written to audit logs. Railway collects these stdout records in deployment
logs; they are platform logs, not a separate tamper-proof long-term audit
database.

### Isolation boundary

This is a capability-isolated AST interpreter inside the runtime container.
It is not a separate kernel namespace, gVisor container, or Firecracker
microVM. It prevents submitted Python from reaching host APIs because the
source is interpreted by an explicit allowlist rather than executed by CPython.
Do not enable unrestricted native or arbitrary Python execution until a
disposable per-job microVM or equivalent OS-enforced sandbox is deployed.

## Firecracker microVM worker (implementation branch)

A self-hosted Firecracker worker and Railway forwarding adapter are prepared on
branch `shanz-firecracker-microvm`. The host worker runs one real CPython
process per disposable Firecracker microVM, with a dedicated network namespace,
no guest NIC, Jailer cgroups, guest process/resource limits, bounded stdout and
stderr, and structured audit events. It is **not deployed or live-tested**
because a qualifying free KVM host has not been verified.

The current Simafri Free VPS offer (0.5 vCPU / 512 MiB RAM) is below the worker's
minimum host profile and does not promise `/dev/kvm`. Render Sandboxes are
metered. Vercel Hobby Sandbox has free allowances but is restricted to
personal/non-commercial projects. Do not use it for SHANZ TECH production.

To enable later, configure Railway secrets `MICROVM_WORKER_URL`,
`MICROVM_WORKER_TOKEN`, `MICROVM_ACCESS_CLIENT_ID`, and
`MICROVM_ACCESS_CLIENT_SECRET`. If any microVM setting is supplied without
the full set, `python.execute` fails closed. Without these settings, the
existing restricted AST interpreter remains active.

## Cloudflare control plane

The Cloudflare Worker `shanz-runtime-control` is the gateway. It checks the
Founder identity, applies an origin allowlist, and forwards only approved
operations to Railway. Railway repeats Founder authentication.

## Providers

- Railway: primary Python runtime.
- Cloudflare Workers: control plane / gateway.
- Render: planned backup; free service creation returned HTTP 402 requesting
  payment information. No card or paid plan was added.
