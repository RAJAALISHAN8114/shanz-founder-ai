# SHANZ isolated CPython microVM worker

## Status

The self-hosted Firecracker worker source is implemented on branch
`shanz-firecracker-microvm`. It is **not deployed or live-verified**. It must
run on a dedicated Linux host that exposes hardware virtualization and
`/dev/kvm`; Railway's ordinary application container is not assumed to be a
KVM host.

## Architecture

1. Cloudflare remains the Founder-facing control plane.
2. Railway's Python API verifies the Founder JWT and is the authenticated
   coordinator. When configured, it forwards only `python.execute` to this
   worker using a separate server-to-server token.
3. The worker binds to `127.0.0.1:8787`. Publish it only through a Cloudflare
   Tunnel hostname protected by an Access service-auth policy. Railway sends
   `CF-Access-Client-Id` and `CF-Access-Client-Secret`; the worker also checks a
   separate bearer token. Never expose the origin port.
4. Every job starts a fresh Firecracker process through its matching Jailer
   binary. Each VM has a separate guest kernel and a read-only guest rootfs.
   There is no virtual NIC. The only host/guest channel is job-scoped vsock.
5. The guest agent writes the code to a disposable `/tmp` directory and runs
   real CPython with `-I -S -B` as an unprivileged guest user. It applies CPU,
   address-space, file-size, process-count, descriptor and wall-time limits.
6. The host terminates the VM and deletes the per-job jail on success or error.
   Structured audit events contain request ID, source SHA-256, status, duration
   and VM ID; they never contain source code, stdout/stderr, secrets or tokens.

## Initial limits

| Control | Initial value |
|---|---:|
| vCPU per job | 1 |
| Guest RAM | 512 MiB |
| Host cgroup memory cap | 768 MiB |
| Host cgroup CPU quota | 1 CPU |
| Concurrent jobs per host | 1 |
| Python source | 48 KiB |
| Guest wall timeout | 8 seconds |
| Guest CPU rlimit | 5 seconds |
| Guest address-space limit | 384 MiB |
| Output per stream | 24 KiB |
| Guest temporary filesystem | 64 MiB |
| Guest network | No virtual NIC |
| Host API bind | 127.0.0.1 only |

The host profile requires at least 2 GiB RAM and at least 2 GiB free disk for
the trusted image and temporary VM state. Limits are conservative starting
values and must be load-tested before increasing concurrency.

## Host prerequisites

- Linux x86_64 or aarch64 with hardware virtualization exposed.
- Read/write access to `/dev/kvm`.
- cgroup v2 with CPU, memory and pids controllers enabled.
- Matching, checksum-verified Firecracker and Jailer binaries from the same
  release.
- Patched minimal guest kernel with `CONFIG_VIRTIO_VSOCKETS=y` and virtio block
  support.
- Host kernel support required by Firecracker's vsock device.
- Minimal guest rootfs with CPython 3.12+, systemd, the `shanzguest` user,
  `/opt/shanz/guest_agent.py`, and the supplied guest systemd unit.
- Root-owned, immutable kernel and rootfs images.

Run `runtime/microvm/preflight.sh` as root. It intentionally fails if KVM is
not available. Never replace missing KVM with privileged Docker or an ordinary
container and label that a microVM.

## Guest image preparation

Build a minimal Debian/Ubuntu guest image on a trusted build host. Install
CPython 3.12+ and systemd; create a locked non-login `shanzguest` account; copy
`guest_agent.py` to `/opt/shanz/guest_agent.py`; install and enable
`shanz-vsock-agent.service`. Configure volatile/read-only state using the
kernel argument `systemd.volatile=state`. The guest kernel must include virtio
block and vsock support. Validate that the guest agent can bind an AF_VSOCK
socket on port 5000. The guest image must contain no API keys, SSH keys, cloud
credentials, customer files or production secrets.

The worker shares only immutable base images. Each job gets a unique jail
directory, uid/gid, cgroup and vsock socket. Keep Firecracker's default seccomp
filters enabled; never use `--no-seccomp`.

## Install outline

1. Install Firecracker and its matching Jailer binary from the same verified
   release; verify checksums and keep both patched.
2. Place the guest kernel at `/var/lib/shanz-microvm/vmlinux` and rootfs at
   `/var/lib/shanz-microvm/guest-rootfs.ext4`. Both must be root-owned and not
   writable by group or other users.
3. Create host directories with `sudo install -d -m 0755 /srv/jailer /var/lib/shanz-microvm /run/netns`.
   Install `host.py` and `preflight.sh` under `/opt/shanz-microvm/`; run
   `sudo chmod 0755 /opt/shanz-microvm/preflight.sh`; install
   `shanz-microvm-worker.service`.
4. Create `/etc/shanz-microvm/worker.env` with a random
   `MICROVM_API_TOKEN` (minimum 32 characters). Never place this token in the
   guest image or guest environment. Store the same value as Railway
   `MICROVM_WORKER_TOKEN`; configure Railway `MICROVM_WORKER_URL` with the
   Cloudflare Access-protected hostname, plus `MICROVM_ACCESS_CLIENT_ID` and
   `MICROVM_ACCESS_CLIENT_SECRET`.
5. Configure Cloudflare Tunnel to route a private hostname to
   `http://127.0.0.1:8787` and require Cloudflare Access service authentication.
   Keep the host port closed to public ingress.
6. Run preflight, then start the service. `GET /health` must report
   `ready: true`.
7. Run the isolation acceptance suite before routing any production jobs.

## API contract

The host exposes `POST /v1/execute` with
`Authorization: Bearer <MICROVM_API_TOKEN>` and JSON
`{ "code": "..." }`. It returns stdout, stderr, exit code, timeout state,
execution mode, request ID and VM ID.

Railway verifies the Founder JWT first, then calls this endpoint using its
server-side `MICROVM_WORKER_TOKEN` and `MICROVM_WORKER_URL`, together with the
Cloudflare Access service-token headers configured by
`MICROVM_ACCESS_CLIENT_ID` and `MICROVM_ACCESS_CLIENT_SECRET`. These secrets
must never reach a browser or guest process. If the microVM worker is configured but
unavailable, Railway must fail closed rather than silently execute in a weaker
environment.

## Free-first hosting assessment

- Simafri Free VPS advertises 0.5 vCPU, 512 MiB RAM and 3 GB disk. That is below
  this worker's minimum host profile, and its public offer does not promise
  `/dev/kvm` or nested virtualization. Do not deploy Firecracker there unless
  a provisioned instance passes every preflight check and has sufficient
  resources.
- Render Sandboxes are genuine disposable microVMs, but their current pricing
  meters active CPU and provisioned memory. They are not a zero-cost production
  execution path.
- Vercel Hobby includes a limited free Sandbox allowance, but Vercel states
  Hobby Sandbox use is for personal/non-commercial projects. SHANZ TECH
  production workloads must not depend on that allowance.
- Therefore, no eligible no-card zero-cost production KVM host is verified at
  this time. Keep the existing bounded AST interpreter for its limited feature
  set. Do not claim unrestricted CPython is live until a suitable host passes
  preflight and end-to-end isolation tests.

## Security caveats

MicroVM isolation is defense in depth, not a claim of invulnerability. Patch
host and guest kernels; verify Firecracker/Jailer binary integrity; protect the
host API with Cloudflare Access service auth; keep rate/concurrency controls;
use no guest NIC; and audit VM cleanup. The initial worker does not support
pip installs, arbitrary egress, persistent disks, secrets or multi-tenant
concurrency.
