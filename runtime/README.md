# SHANZ Cloud Worker Runtime

This branch contains the first cloud runtime service, separate from the main
website deployment.

## Python runtime

- Path: `runtime/python/`
- Container runs as unprivileged UID/GID 65532.
- Uses Python 3.12 and only the Python standard library.
- Health endpoint: `GET /health`.
- Authenticated operation endpoint: `POST /v1/run`.
- Founder identity is checked against Supabase Auth on each task request.
- Runtime environment values: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`,
  and `FOUNDER_USER_ID`.
- Operations currently allowlisted: `python.version`, `math.calculate`,
  `hash.sha256`, and `json.validate`.
- Arbitrary source-code execution is intentionally disabled. A stronger
  per-job sandbox is required before enabling arbitrary code.

## Control plane

The Cloudflare Worker is deployed separately as `shanz-runtime-control`.
It checks the Founder identity through Supabase Auth, applies an origin allowlist,
then forwards only the Python operations allowlisted by the runtime. The Python
service repeats Founder verification as defense in depth. Publishable Supabase
keys are public client credentials, not service-role secrets.

## Providers

- Railway: primary Python runtime.
- Cloudflare Workers: control plane / gateway.
- Render: planned backup. Creation is currently blocked because Render's API
  returned HTTP 402 requesting payment information; no card or paid plan was added.
