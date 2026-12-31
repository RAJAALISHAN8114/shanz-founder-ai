# SHANZ Python Individual Worker Runtime

## What is enforced

- Worker-originated `POST /v1/run` requests must pass a separate per-worker identity. Founder-originated requests retain the existing Founder authentication path.
- Worker requests use headers: `X-Shanz-Worker-ID` and `X-Shanz-Worker-Token`. A worker does not receive or reuse the Founder's bearer token.
- Worker IDs follow the company-wide `SHA-0001` format.
- Each worker has an individually provisioned random token. Only its SHA-256 digest is stored in the runtime registry.
- The registry is read from `SHANZ_PYTHON_WORKER_REGISTRY` (JSON secret environment variable).
- Roles are allowlisted in code; a worker cannot self-assign a role or add operations.
- Each worker gets a distinct private directory (0700) under `SHANZ_PYTHON_WORKSPACE_ROOT` (default `/tmp/shanz-python-workers`).
- Requests for the same worker are serialized; different workers use separate locks.
- The AST interpreter still has no import, filesystem, process, socket, reflection, or attribute access. The workspace is therefore a private runtime boundary, not a filesystem API exposed to submitted Python code.

## Supported roles

| Role | Allowed operations |
|---|---|
| `python_application` | `python.execute`, `math.calculate`, `json.validate` |
| `python_backend` | `python.execute`, `json.validate` |
| `python_automation` | `python.execute`, `hash.sha256`, `json.validate` |
| `python_qa` | `python.execute`, `math.calculate`, `json.validate`, `hash.sha256` |
| `python_repair` | `python.execute`, `math.calculate`, `json.validate` |
| `python_data_ai` | `python.execute`, `math.calculate`, `json.validate`, `hash.sha256` |

A role is assigned only after Founder-approved worker profile review. Do not assign every Python-enabled database mapping to a role automatically.

## Registry provisioning

Create a different high-entropy token for each approved Python specialist outside this repository. Put only its SHA-256 digest in the registry secret. Example shape (placeholder digest only):

```json
{
  "SHA-0001": {
    "role": "python_application",
    "token_sha256": "REPLACE_WITH_64_LOWERCASE_HEX_SHA256_CHARACTERS",
    "enabled": true
  },
  "SHA-0002": {
    "role": "python_qa",
    "token_sha256": "REPLACE_WITH_A_DIFFERENT_64_CHARACTER_SHA256",
    "enabled": true
  }
}
```

Never commit real worker tokens, token digests, user data, or production secrets. A disabled worker must have `enabled: false` or be removed from the registry. Missing or invalid registry configuration fails closed (503); unknown, disabled, invalid, or out-of-role workers are denied.

The worker caller must send its raw token in `X-Shanz-Worker-Token` and its company ID in `X-Shanz-Worker-ID`. Do not log or expose the token. Founder requests without worker headers continue to use the existing Founder bearer-token check.

## Current worker roster audit (read-only)

The current Supabase tool-access table contains 242 Python primary-tool mappings, but these are spread across 10 different tool profiles and departments. That mapping is not proof that all those workers are Python specialists. The clearest current specialist candidates are 45 `software_development` and 5 `data_analytics` profiles; only two of those 50 are currently marked active. The remaining profiles include operations, finance, customer support, research, publishing, leadership, audit, and other non-Python roles. Do not grant Python execution to all 242 rows. Final per-worker role assignment and token provisioning require the Founder-approved roster and must be done individually.

## Runtime and deployment status

This feature branch contains code and tests only. It is not deployed. Production Railway currently has no verified per-worker registry configured, and the existing caller has not yet been updated to supply worker identity headers. Do not deploy this change until the approved Python worker IDs/roles and caller integration are ready. No Supabase schema/data or production secrets are changed by this branch.

## Verification

Run:

```sh
python -m unittest discover -v
```

The Docker build runs the same full test discovery before creating the runtime image.
