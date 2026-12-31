# SHANZ Cloud Worker Runtime

This branch contains the first cloud runtime service, separate from the main
website deployment.

## Python runtime

- Path: `runtime/python/`
- Container runs as unprivileged UID/GID 65532.
- Uses Python 3.12 and only the Python standard library.
- Health endpoint: `GET /health`.
- Authenticated operation endpoint: `POST /v1/run`.
- Required secret: `SHANZ_RUNTIME_TOKEN`.
- Operations currently allowlisted: `python.version`, `math.calculate`,
  `hash.sha256`, and `json.validate`.
- Arbitrary source-code execution is intentionally disabled. A separate,
  stronger per-job sandbox is required before enabling arbitrary code.

## Control plane

The Cloudflare Worker is deployed separately as `shanz-runtime-control`.
It authenticates the Founder against Supabase Auth and then forwards only
allowlisted requests to the Python service. Runtime credentials belong in
provider secret stores, never in this repository.

## Free-tier constraints

Railway is the primary runtime host. Render is a free-tier backup and may
spin down when idle. The Cloudflare Worker is the edge control plane.
