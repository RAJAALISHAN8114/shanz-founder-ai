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
| `client_acquisition` | `python.execute`, `json.validate`, `hash.sha256` |
| `customer_support` | `python.execute`, `json.validate` |
| `data_analytics` | `python.execute`, `math.calculate`, `json.validate`, `hash.sha256` |
| `defensive_security` | `python.execute`, `json.validate`, `hash.sha256` |
| `finance_controlled` | `python.execute`, `math.calculate`, `json.validate` |
| `general_research` | `python.execute`, `math.calculate`, `json.validate`, `hash.sha256` |
| `independent_audit` | `python.execute`, `math.calculate`, `json.validate`, `hash.sha256` |
| `jarvis_master_control` | `python.execute`, `math.calculate`, `json.validate`, `hash.sha256` |
| `leadership_coordination` | `python.execute`, `json.validate` |
| `operations_coordination` | `python.execute`, `json.validate`, `hash.sha256` |
| `publishing_release` | `python.execute`, `json.validate`, `hash.sha256` |
| `social_media_marketing` | `python.execute`, `json.validate`, `hash.sha256` |
| `software_development` | `python.execute`, `math.calculate`, `json.validate`, `hash.sha256` |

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

**Known integration gap:** the current Supabase tool router still routes only the Supabase adapter; it does not forward worker identity headers to this runtime. The separate founder-only bridge is a restricted test scaffold, not the JARVIS worker caller. It currently targets a legacy test URL and a different request path, so it must not be treated as a working production integration.

## Current worker roster audit (read-only)

A fresh read-only Supabase audit on 2027-01-01 found **280 active, approved, execution-enabled Python mappings** across these role profiles:

| Profile | Workers |
|---|---:|
| operations_coordination | 65 |
| software_development | 45 |
| defensive_security | 34 |
| independent_audit | 28 |
| general_research | 28 |
| leadership_coordination | 23 |
| publishing_release | 19 |
| finance_controlled | 16 |
| customer_support | 12 |
| data_analytics | 5 |
| client_acquisition | 2 |
| social_media_marketing | 2 |
| jarvis_master_control | 1 |
| **Total** | **280** |

The other 15 active Cyber Security workers have Kali-focused profiles and are not in the current Python mapping. These 280 mappings are the approved source roster for the next provisioning step; they are not proof of live runtime access. Each worker still needs a unique credential and matching role registry record.

## Runtime and deployment status

This feature branch contains code and tests only. It is not deployed. Production Railway currently has no `SHANZ_PYTHON_WORKER_REGISTRY` variable, and the existing JARVIS caller has not yet been updated to supply worker identity headers. Per-worker workspace directories are created and isolated at request time, but the restricted AST interpreter does not expose filesystem access; durable worker workspace state is not yet connected to jobs. Do not deploy this change until credential provisioning, caller integration, and workspace attachment are complete. No Supabase schema/data or production secrets are changed by this branch.

## Verification

Run:

```sh
python -m unittest discover -v
```

The Docker build runs the same full test discovery before creating the runtime image.
