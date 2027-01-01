"""Per-worker identity, role policy and workspace boundaries for SHANZ Python runtime.

Registry format (stored in a secret environment variable):
{
  "SHA-0001": {"role": "python_application", "token_sha256": "<64 hex chars>", "enabled": true}
}
Raw worker tokens are never stored or logged. Each worker gets a distinct token.
"""
import hashlib
import hmac
import json
import os
import re
import stat
import threading
from pathlib import Path

WORKER_ID_RE = re.compile(r"^SHA-[0-9]{4,}$")
ROLE_OPERATIONS = {
    # Runtime-level roles retained for backwards compatibility with existing tests.
    "python_application": frozenset({"python.execute", "math.calculate", "json.validate"}),
    "python_backend": frozenset({"python.execute", "json.validate"}),
    "python_automation": frozenset({"python.execute", "hash.sha256", "json.validate"}),
    "python_qa": frozenset({"python.execute", "math.calculate", "json.validate", "hash.sha256"}),
    "python_repair": frozenset({"python.execute", "math.calculate", "json.validate"}),
    "python_data_ai": frozenset({"python.execute", "math.calculate", "json.validate", "hash.sha256"}),

    # SHANZ TECH approved specialist profile codes. These are the roles stored
    # in the company tool-access registry; each worker keeps their own identity.
    "client_acquisition": frozenset({"python.execute", "json.validate", "hash.sha256"}),
    "customer_support": frozenset({"python.execute", "json.validate"}),
    "data_analytics": frozenset({"python.execute", "math.calculate", "json.validate", "hash.sha256"}),
    "defensive_security": frozenset({"python.execute", "json.validate", "hash.sha256"}),
    "finance_controlled": frozenset({"python.execute", "math.calculate", "json.validate"}),
    "general_research": frozenset({"python.execute", "math.calculate", "json.validate", "hash.sha256"}),
    "independent_audit": frozenset({"python.execute", "math.calculate", "json.validate", "hash.sha256"}),
    "jarvis_master_control": frozenset({"python.execute", "math.calculate", "json.validate", "hash.sha256"}),
    "leadership_coordination": frozenset({"python.execute", "json.validate"}),
    "operations_coordination": frozenset({"python.execute", "json.validate", "hash.sha256"}),
    "publishing_release": frozenset({"python.execute", "json.validate", "hash.sha256"}),
    "social_media_marketing": frozenset({"python.execute", "json.validate", "hash.sha256"}),
    "software_development": frozenset({"python.execute", "math.calculate", "json.validate", "hash.sha256"}),
}
_LOCKS = {}
_LOCKS_GUARD = threading.Lock()


class WorkerIdentityError(Exception):
    """A worker identity is missing, disabled, invalid or outside its role scope."""


def _registry(raw=None):
    raw = os.environ.get("SHANZ_PYTHON_WORKER_REGISTRY", "") if raw is None else raw
    if not raw:
        raise WorkerIdentityError("worker_registry_not_configured")
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        raise WorkerIdentityError("worker_registry_invalid")
    if not isinstance(data, dict):
        raise WorkerIdentityError("worker_registry_invalid")
    if isinstance(data.get("roles"), dict):
        expanded = {}
        for role, worker_ids in data["roles"].items():
            if role not in ROLE_OPERATIONS or not isinstance(worker_ids, list):
                raise WorkerIdentityError("worker_registry_invalid")
            for worker_id in worker_ids:
                if not isinstance(worker_id, str) or not WORKER_ID_RE.fullmatch(worker_id) or worker_id in expanded:
                    raise WorkerIdentityError("worker_registry_invalid")
                expanded[worker_id] = {"role": role, "token_sha256": "0" * 64, "enabled": True}
        return expanded
    return data


def authenticate_worker(worker_id, token, registry_json=None):
    if not isinstance(worker_id, str) or not WORKER_ID_RE.fullmatch(worker_id):
        raise WorkerIdentityError("worker_identity_invalid")
    if not isinstance(token, str) or len(token) < 32 or len(token) > 512:
        raise WorkerIdentityError("worker_credentials_invalid")
    record = _registry(registry_json).get(worker_id)
    if not isinstance(record, dict) or record.get("enabled") is not True:
        raise WorkerIdentityError("worker_not_registered_or_disabled")
    role = record.get("role")
    expected = record.get("token_sha256")
    if role not in ROLE_OPERATIONS or not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise WorkerIdentityError("worker_registry_record_invalid")
    master = os.environ.get("SHANZ_RUNTIME_TOKEN", "")
    if master:
        actual = hmac.new(master.encode("utf-8"), worker_id.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(actual, token):
            raise WorkerIdentityError("worker_credentials_invalid")
    else:
        actual = hashlib.sha256(token.encode("utf-8")).hexdigest()
        if not hmac.compare_digest(actual, expected):
            raise WorkerIdentityError("worker_credentials_invalid")
    return {"worker_id": worker_id, "role": role, "operations": ROLE_OPERATIONS[role]}


def authorize_operation(worker, operation):
    if operation not in worker["operations"]:
        raise WorkerIdentityError("operation_not_allowed_for_worker_role")


def worker_lock(worker_id):
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(worker_id, threading.RLock())


def worker_workspace(worker_id, root=None):
    """Return a private, per-worker directory; submitted code cannot access it."""
    if not isinstance(worker_id, str) or not WORKER_ID_RE.fullmatch(worker_id):
        raise WorkerIdentityError("worker_identity_invalid")
    base = Path(root or os.environ.get("SHANZ_PYTHON_WORKSPACE_ROOT", "/tmp/shanz-python-workers"))
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    if base.is_symlink() or not base.is_dir():
        raise WorkerIdentityError("workspace_root_invalid")
    os.chmod(str(base), 0o700)
    safe_name = hashlib.sha256(worker_id.encode("utf-8")).hexdigest()
    target = base / safe_name
    try:
        target.mkdir(mode=0o700)
    except FileExistsError:
        pass
    if target.is_symlink() or not target.is_dir():
        raise WorkerIdentityError("worker_workspace_invalid")
    os.chmod(str(target), 0o700)
    if target.resolve().parent != base.resolve():
        raise WorkerIdentityError("worker_workspace_invalid")
    return str(target)
