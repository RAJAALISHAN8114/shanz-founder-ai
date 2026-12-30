# SHANZ TECH — Python Runtime Prototype

Status: **prototype only; not deployed; not connected to Supabase; no workers activated.**

## Purpose
A first cloud-runtime proof of concept for one test worker. It accepts a single,
strictly allowlisted Python expression operation over HTTP and executes it in
Python. It is intentionally not a general-purpose code runner.

## Safety boundaries
- Bearer token required for execution; configure `SHANZ_RUNTIME_TOKEN`.
- Only the `python.expression` operation is accepted.
- Expression interpreter uses Python AST nodes from an explicit allowlist.
- No `eval`, `exec`, imports, attribute access, filesystem, subprocess, or network
  operations are exposed to submitted expressions.
- Request and expression sizes and AST node count are bounded.
- This prototype does not read worker records, job queues, tool credentials, or
  Founder approvals. It cannot change worker permissions or execute external
  actions.

## Run locally for developer testing
```bash
export SHANZ_RUNTIME_TOKEN='set-a-long-random-secret'
python runtime.py
```

Health: `GET /health`

Execution: `POST /v1/execute` with
`Authorization: Bearer <token>` and JSON body:
```json
{"operation":"python.expression","expression":"(12 + 8) * 2"}
```

Run tests:
```bash
python -m unittest -v
```

## Next integration gates
1. Verify the prototype in a disposable test environment.
2. Select a currently connected cloud host that supports a Python process and
   confirm its free-tier constraints. Current Render workspace inspection found
   no existing services; do not assume an always-on free background worker.
3. Design a queue adapter against the real SHANZ job schema only after inspecting
   that schema. Do not guess table/column names.
4. Add Founder-authenticated job admission and persist audit records.
5. Run one designated test worker only after the Founder explicitly approves
   the deployment and test task.
6. Keep the existing per-worker Founder approval gate; no bulk activation.

## Important
This prototype is a restricted expression evaluator, not a secure arbitrary-code
sandbox. Do not expose it to the public internet or use it for untrusted
arbitrary scripts. Production isolation requires a dedicated container/VM
boundary, strict resource limits, network policy, and reviewed authentication.
