#!/usr/bin/env python3
"""SHANZ Python Worker Runtime.

Python jobs run in a deliberately small AST interpreter. Submitted source is
never passed to eval(), exec(), a shell, or the host Python interpreter. The
interpreter has no import, filesystem, process, socket, reflection, or attribute
access capability. This is an application-level language sandbox, not a
separate kernel/microVM boundary; do not use it for arbitrary hostile native
code until a disposable microVM runner is available.
"""
import ast
import hashlib
import json
import logging
import math
import operator
import os
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

SERVICE_NAME = "shanz-python-worker-runtime"
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_PUBLISHABLE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
FOUNDER_USER_ID = os.environ.get("FOUNDER_USER_ID", "51fb05d1-d483-435e-afce-5deca2713b49")
PORT = int(os.environ.get("PORT", "8080"))
MICROVM_WORKER_URL = os.environ.get("MICROVM_WORKER_URL", "").rstrip("/")
MICROVM_WORKER_TOKEN = os.environ.get("MICROVM_WORKER_TOKEN", "")
MICROVM_ACCESS_CLIENT_ID = os.environ.get("MICROVM_ACCESS_CLIENT_ID", "")
MICROVM_ACCESS_CLIENT_SECRET = os.environ.get("MICROVM_ACCESS_CLIENT_SECRET", "")
MICROVM_URL_PARTS = urlsplit(MICROVM_WORKER_URL)
MICROVM_CONFIGURED = bool(MICROVM_URL_PARTS.scheme == "https" and MICROVM_URL_PARTS.hostname and not MICROVM_URL_PARTS.username and not MICROVM_URL_PARTS.password and not MICROVM_URL_PARTS.query and not MICROVM_URL_PARTS.fragment and len(MICROVM_WORKER_TOKEN) >= 32 and MICROVM_ACCESS_CLIENT_ID and MICROVM_ACCESS_CLIENT_SECRET)

MAX_BODY_BYTES = 65536
MAX_SOURCE_BYTES = 48 * 1024
MAX_AST_NODES = 256
MAX_STEPS = 20000
MAX_LOOP_ITEMS = 1000
MAX_OUTPUT_BYTES = 16384
MAX_VALUE_BYTES = 4096
MAX_COLLECTION_ITEMS = 1000
MAX_NUMBER = 1_000_000_000_000
JOB_TIMEOUT_SECONDS = 2.0
MAX_CONCURRENT_JOBS = 2
JOB_SLOTS = threading.BoundedSemaphore(MAX_CONCURRENT_JOBS)

BINARY_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
COMPARE_OPS = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
    ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
    ast.Is: lambda a, b: a is b, ast.IsNot: lambda a, b: a is not b,
}


class JobError(Exception):
    pass


class JobTimeout(JobError):
    pass


class MicroVMUnavailable(JobError):
    pass


class StepLimit(JobError):
    pass


class OutputLimit(JobError):
    pass


class _Break(Exception):
    pass


class _Continue(Exception):
    pass


def audit(event, **fields):
    record = {
        "event": event,
        "service": SERVICE_NAME,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **fields,
    }
    # Structured stdout is collected by Railway deployment logs. Never log
    # source code, request bodies, access tokens, or user-provided values.
    sys.stdout.write(json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n")
    sys.stdout.flush()


def verify_founder(authorization):
    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        return "not_configured", None
    if not authorization.startswith("Bearer ") or len(authorization) > 8192:
        return "unauthorized", None
    request = Request(
        SUPABASE_URL + "/auth/v1/user",
        headers={"apikey": SUPABASE_PUBLISHABLE_KEY,
                 "Authorization": authorization, "Accept": "application/json"},
        method="GET",
    )
    try:
        with urlopen(request, timeout=6) as response:
            user = json.loads(response.read(16384).decode("utf-8"))
    except HTTPError as exc:
        return ("unauthorized" if exc.code in (400, 401, 403) else "auth_unavailable"), None
    except (URLError, TimeoutError, OSError, ValueError):
        return "auth_unavailable", None
    if not isinstance(user, dict) or user.get("id") != FOUNDER_USER_ID:
        return "not_founder", None
    return "ok", user.get("id")


def validate_value(value, depth=0):
    if depth > 8:
        raise JobError("Value nesting limit exceeded.")
    if value is None or isinstance(value, (bool, int)):
        if isinstance(value, int) and not isinstance(value, bool) and abs(value) > MAX_NUMBER:
            raise JobError("Numeric value limit exceeded.")
        return value
    if isinstance(value, float):
        if not math.isfinite(value) or abs(value) > MAX_NUMBER:
            raise JobError("Numeric value limit exceeded.")
        return value
    if isinstance(value, str):
        if len(value.encode("utf-8")) > MAX_VALUE_BYTES:
            raise JobError("String size limit exceeded.")
        return value
    if isinstance(value, (list, tuple)):
        if len(value) > MAX_COLLECTION_ITEMS:
            raise JobError("Collection size limit exceeded.")
        for item in value:
            validate_value(item, depth + 1)
        return value
    if isinstance(value, dict):
        if len(value) > MAX_COLLECTION_ITEMS:
            raise JobError("Collection size limit exceeded.")
        for key, item in value.items():
            if not isinstance(key, (str, int, bool)):
                raise JobError("Only simple dictionary keys are supported.")
            validate_value(key, depth + 1)
            validate_value(item, depth + 1)
        return value
    raise JobError("Unsupported value type.")


def bounded_binary(op, left, right):
    if isinstance(op, ast.Pow) and (not isinstance(right, (int, float)) or abs(right) > 8):
        raise JobError("Exponent limit exceeded.")
    if isinstance(op, ast.Mult):
        if isinstance(left, (str, list, tuple)) and isinstance(right, int):
            limit = MAX_VALUE_BYTES if isinstance(left, str) else MAX_COLLECTION_ITEMS
            if len(left) * max(0, right) > limit:
                raise JobError("Repeated value size limit exceeded.")
        if isinstance(right, (str, list, tuple)) and isinstance(left, int):
            limit = MAX_VALUE_BYTES if isinstance(right, str) else MAX_COLLECTION_ITEMS
            if len(right) * max(0, left) > limit:
                raise JobError("Repeated value size limit exceeded.")
    result = BINARY_OPS[type(op)](left, right)
    return validate_value(result)


class PythonJob:
    def __init__(self, source):
        self.source = source
        self.deadline = time.monotonic() + JOB_TIMEOUT_SECONDS
        self.steps = 0
        self.output = []
        self.output_bytes = 0
        self.output_truncated = False
        self.env = {
            "True": True, "False": False, "None": None,
        }
        self.functions = {
            "len": len, "sum": sum, "min": min, "max": max,
            "abs": abs, "round": round, "sorted": sorted,
            "int": int, "float": float, "str": str, "bool": bool,
            "range": self.safe_range, "print": self.safe_print,
        }

    def tick(self):
        self.steps += 1
        if self.steps > MAX_STEPS:
            raise StepLimit("Instruction step limit exceeded.")
        if time.monotonic() > self.deadline:
            raise JobTimeout("Job wall-clock timeout exceeded.")

    def safe_range(self, *args):
        result = range(*args)
        if len(result) > MAX_LOOP_ITEMS:
            raise JobError("range() item limit exceeded.")
        return tuple(result)

    def safe_print(self, *values, sep=" ", end="\n"):
        if not isinstance(sep, str) or not isinstance(end, str):
            raise JobError("print sep/end must be text.")
        text = sep.join(str(v) for v in values) + end
        encoded = text.encode("utf-8")
        remaining = MAX_OUTPUT_BYTES - self.output_bytes
        if len(encoded) > remaining:
            clipped = encoded[:max(0, remaining)].decode("utf-8", "ignore")
            if clipped:
                self.output.append(clipped)
                self.output_bytes += len(clipped.encode("utf-8"))
            self.output_truncated = True
            raise OutputLimit("Captured output limit exceeded.")
        self.output.append(text)
        self.output_bytes += len(encoded)
        return None

    def expression(self, node):
        self.tick()
        if isinstance(node, ast.Constant):
            return validate_value(node.value)
        if isinstance(node, ast.Name):
            if node.id in self.env:
                return self.env[node.id]
            raise JobError("Unknown name: " + node.id[:64])
        if isinstance(node, (ast.List, ast.Tuple)):
            if len(node.elts) > MAX_COLLECTION_ITEMS:
                raise JobError("Collection size limit exceeded.")
            values = [self.expression(x) for x in node.elts]
            return values if isinstance(node, ast.List) else tuple(values)
        if isinstance(node, ast.Dict):
            if len(node.keys) > MAX_COLLECTION_ITEMS:
                raise JobError("Dictionary size limit exceeded.")
            return validate_value({self.expression(k): self.expression(v)
                                   for k, v in zip(node.keys, node.values)})
        if isinstance(node, ast.BinOp) and type(node.op) in BINARY_OPS:
            return bounded_binary(node.op, self.expression(node.left), self.expression(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY_OPS:
            return validate_value(UNARY_OPS[type(node.op)](self.expression(node.operand)))
        if isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                result = True
                for item in node.values:
                    result = self.expression(item)
                    if not result:
                        return result
                return result
            result = False
            for item in node.values:
                result = self.expression(item)
                if result:
                    return result
            return result
        if isinstance(node, ast.Compare):
            left = self.expression(node.left)
            for op, comparator in zip(node.ops, node.comparators):
                if type(op) not in COMPARE_OPS:
                    raise JobError("Comparison is not supported.")
                right = self.expression(comparator)
                if not COMPARE_OPS[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.IfExp):
            return self.expression(node.body if self.expression(node.test) else node.orelse)
        if isinstance(node, ast.Subscript):
            value = self.expression(node.value)
            if isinstance(node.slice, ast.Slice):
                lower = self.expression(node.slice.lower) if node.slice.lower else None
                upper = self.expression(node.slice.upper) if node.slice.upper else None
                step = self.expression(node.slice.step) if node.slice.step else None
                result = value[slice(lower, upper, step)]
            else:
                result = value[self.expression(node.slice)]
            return validate_value(result)
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in self.functions:
                raise JobError("Only approved built-in functions can be called.")
            if node.keywords:
                if node.func.id != "print" or any(k.arg not in ("sep", "end") for k in node.keywords):
                    raise JobError("Keyword arguments are not supported.")
            args = [self.expression(arg) for arg in node.args]
            kwargs = {k.arg: self.expression(k.value) for k in node.keywords}
            return validate_value(self.functions[node.func.id](*args, **kwargs))
        raise JobError("Unsupported Python syntax: " + type(node).__name__)

    def assign(self, target, value):
        if (not isinstance(target, ast.Name) or target.id.startswith("_")
                or target.id in ("True", "False", "None")):
            raise JobError("Only simple non-reserved variable assignment is supported.")
        self.env[target.id] = validate_value(value)

    def statements(self, nodes):
        for node in nodes:
            self.tick()
            if isinstance(node, ast.Expr):
                self.expression(node.value)
            elif isinstance(node, ast.Assign):
                value = self.expression(node.value)
                for target in node.targets:
                    self.assign(target, value)
            elif isinstance(node, ast.AnnAssign):
                if node.value is None:
                    raise JobError("Uninitialized annotated variables are not supported.")
                self.assign(node.target, self.expression(node.value))
            elif isinstance(node, ast.AugAssign):
                if not isinstance(node.target, ast.Name) or node.target.id not in self.env:
                    raise JobError("Augmented assignment requires an existing simple variable.")
                if type(node.op) not in BINARY_OPS:
                    raise JobError("Augmented operator is not supported.")
                left = self.env[node.target.id]
                right = self.expression(node.value)
                if isinstance(node.op, ast.Add): result = validate_value(left + right)
                elif isinstance(node.op, ast.Sub): result = validate_value(left - right)
                elif isinstance(node.op, ast.Mult): result = bounded_binary(ast.Mult(), left, right)
                elif isinstance(node.op, ast.Div): result = validate_value(left / right)
                elif isinstance(node.op, ast.FloorDiv): result = validate_value(left // right)
                elif isinstance(node.op, ast.Mod): result = validate_value(left % right)
                elif isinstance(node.op, ast.Pow): result = bounded_binary(ast.Pow(), left, right)
                else: raise JobError("Augmented operator is not supported.")
                self.env[node.target.id] = result
            elif isinstance(node, ast.If):
                self.statements(node.body if self.expression(node.test) else node.orelse)
            elif isinstance(node, ast.For):
                if not isinstance(node.target, ast.Name):
                    raise JobError("for-loop target must be a simple variable.")
                iterable = self.expression(node.iter)
                if not isinstance(iterable, (range, list, tuple, str, dict)):
                    raise JobError("for-loop iterable type is not supported.")
                if len(iterable) > MAX_LOOP_ITEMS:
                    raise JobError("Loop item limit exceeded.")
                for item in iterable:
                    self.tick()
                    self.env[node.target.id] = item
                    try:
                        self.statements(node.body)
                    except _Continue:
                        continue
                    except _Break:
                        break
                self.statements(node.orelse)
            elif isinstance(node, ast.While):
                iterations = 0
                while self.expression(node.test):
                    self.tick()
                    iterations += 1
                    if iterations > MAX_LOOP_ITEMS:
                        raise JobError("while-loop iteration limit exceeded.")
                    try:
                        self.statements(node.body)
                    except _Continue:
                        continue
                    except _Break:
                        break
                else:
                    self.statements(node.orelse)
            elif isinstance(node, ast.Break):
                raise _Break()
            elif isinstance(node, ast.Continue):
                raise _Continue()
            elif isinstance(node, ast.Pass):
                continue
            else:
                raise JobError("Unsupported Python statement: " + type(node).__name__)

    def run(self):
        tree = ast.parse(self.source, mode="exec")
        if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
            raise JobError("Python syntax tree is too large.")
        self.statements(tree.body)
        return {
            "stdout": "".join(self.output),
            "output_truncated": self.output_truncated,
            "steps": self.steps,
            "variables": {k: v for k, v in self.env.items() if not k.startswith("_") and k not in ("True", "False", "None")},
        }


def execute_microvm(source, request_id):
    if not MICROVM_CONFIGURED:
        raise MicroVMUnavailable("microvm_worker_not_configured")
    endpoint = MICROVM_WORKER_URL + "/v1/execute"
    body = json.dumps({"code": source}, separators=(",", ":")).encode("utf-8")
    request = Request(endpoint, data=body, headers={
        "Authorization": "Bearer " + MICROVM_WORKER_TOKEN,
        "X-Shanz-Request-ID": request_id or str(uuid.uuid4()),
        "Content-Type": "application/json",
        "Accept": "application/json",
        "CF-Access-Client-Id": MICROVM_ACCESS_CLIENT_ID,
        "CF-Access-Client-Secret": MICROVM_ACCESS_CLIENT_SECRET,
    }, method="POST")
    try:
        with urlopen(request, timeout=28) as response:
            result = json.loads(response.read(65536).decode("utf-8"))
    except HTTPError as exc:
        raise MicroVMUnavailable("microvm_worker_http_" + str(exc.code))
    except (URLError, TimeoutError, OSError, ValueError):
        raise MicroVMUnavailable("microvm_worker_unavailable")
    if not isinstance(result, dict) or result.get("ok") is not True or not isinstance(result.get("result"), dict):
        raise MicroVMUnavailable("microvm_worker_invalid_response")
    job_result = result["result"]
    if job_result.get("execution_mode") != "firecracker_microvm_cpython":
        raise MicroVMUnavailable("microvm_worker_execution_mode_mismatch")
    return job_result


def run_operation(operation_name, payload, request_id=None):
    if operation_name == "python.version":
        return {"version": sys.version.split()[0], "implementation": "CPython"}
    if operation_name == "math.calculate":
        expression = payload.get("expression")
        if not isinstance(expression, str) or not expression or len(expression) > 256:
            raise JobError("Provide a short numeric expression.")
        source = "print(" + expression + ")"
        job = PythonJob(source)
        return job.run()
    if operation_name == "hash.sha256":
        value = payload.get("value")
        if not isinstance(value, str) or len(value.encode("utf-8")) > MAX_VALUE_BYTES:
            raise JobError("Provide text up to 4096 bytes.")
        return {"sha256": hashlib.sha256(value.encode("utf-8")).hexdigest()}
    if operation_name == "json.validate":
        value = payload.get("value")
        if not isinstance(value, str) or len(value.encode("utf-8")) > MAX_VALUE_BYTES:
            raise JobError("Provide JSON text up to 4096 bytes.")
        try:
            parsed = json.loads(value)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {"valid": False}
        return {"valid": True, "type": type(parsed).__name__}
    if operation_name == "python.execute":
        source = payload.get("code")
        if not isinstance(source, str) or not source.strip():
            raise JobError("Python code is required.")
        if len(source.encode("utf-8")) > MAX_SOURCE_BYTES:
            raise JobError("Python source exceeds 49152 bytes.")
        if MICROVM_WORKER_URL or MICROVM_WORKER_TOKEN or MICROVM_ACCESS_CLIENT_ID or MICROVM_ACCESS_CLIENT_SECRET:
            return execute_microvm(source, request_id)
        job = PythonJob(source)
        result = job.run()
        result["execution_mode"] = "restricted_ast_interpreter"
        return result
    raise JobError("Operation is not in the runtime allowlist.")


class Handler(BaseHTTPRequestHandler):
    server_version = "SHANZ-Python-Runtime/2.0"

    def _send(self, status, data):
        raw = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {
                "ok": True, "service": SERVICE_NAME, "runtime": "python",
                "mode": ("firecracker-microvm-cpython" if MICROVM_CONFIGURED else "capability-isolated-ast-interpreter"),
                "microvm_worker_configured": MICROVM_CONFIGURED,
                "isolated_cpython_enabled": MICROVM_CONFIGURED,
                "founder_auth": bool(SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY),
                "arbitrary_host_python_execution": False,
                "limits": {
                    "source_bytes": MAX_SOURCE_BYTES, "wall_timeout_seconds": (8 if MICROVM_CONFIGURED else JOB_TIMEOUT_SECONDS),
                    "instruction_steps": MAX_STEPS, "loop_items": MAX_LOOP_ITEMS,
                    "output_bytes": MAX_OUTPUT_BYTES, "concurrent_jobs": (1 if MICROVM_CONFIGURED else MAX_CONCURRENT_JOBS),
                    "memory_mb_container": 250,
                },
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            return
        if self.path == "/":
            self._send(200, {"service": SERVICE_NAME, "health": "/health"})
            return
        self._send(404, {"ok": False, "error": "not_found"})

    def do_POST(self):
        if self.path != "/v1/run":
            self._send(404, {"ok": False, "error": "not_found"})
            return

        request_id = self.headers.get("X-Shanz-Request-ID", "")[:64] or str(uuid.uuid4())
        auth_state, founder_id = verify_founder(self.headers.get("Authorization", ""))
        if auth_state != "ok":
            status = 503 if auth_state in ("not_configured", "auth_unavailable") else (403 if auth_state == "not_founder" else 401)
            audit("job_denied", request_id=request_id, reason=auth_state)
            self._send(status, {"ok": False, "error": auth_state, "request_id": request_id})
            return

        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            self._send(415, {"ok": False, "error": "application_json_required", "request_id": request_id})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY_BYTES:
            self._send(413, {"ok": False, "error": "request_size_not_allowed", "request_id": request_id})
            return

        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("payload", {}), dict):
                raise JobError("Request and payload must be JSON objects.")
            operation_name = data.get("operation")
            payload = data.get("payload", {})
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send(400, {"ok": False, "error": str(exc)[:160], "request_id": request_id})
            return

        if not JOB_SLOTS.acquire(blocking=False):
            audit("job_rejected", request_id=request_id, founder_id=founder_id, reason="concurrency_limit")
            self._send(429, {"ok": False, "error": "runtime_busy", "retry_after_seconds": 2, "request_id": request_id})
            return

        started = time.monotonic()
        source = payload.get("code", "") if operation_name == "python.execute" else ""
        code_hash = hashlib.sha256(source.encode("utf-8")).hexdigest() if isinstance(source, str) else None
        audit("job_started", request_id=request_id, founder_id=founder_id,
              operation=operation_name, code_sha256=code_hash)
        try:
            result = run_operation(operation_name, payload, request_id)
            duration_ms = round((time.monotonic() - started) * 1000, 2)
            audit("job_finished", request_id=request_id, founder_id=founder_id,
                  operation=operation_name, status="success", duration_ms=duration_ms,
                  output_bytes=len(json.dumps(result, ensure_ascii=False).encode("utf-8")))
            self._send(200, {"ok": True, "request_id": request_id, "operation": operation_name, "result": result})
        except MicroVMUnavailable as exc:
            duration_ms = round((time.monotonic() - started) * 1000, 2)
            audit("job_finished", request_id=request_id, founder_id=founder_id,
                  operation=operation_name, status="microvm_unavailable",
                  duration_ms=duration_ms, error=type(exc).__name__)
            self._send(503, {"ok": False, "request_id": request_id, "error": "microvm_worker_unavailable"})
        except (JobError, SyntaxError, ZeroDivisionError, OverflowError, TypeError, ValueError) as exc:
            duration_ms = round((time.monotonic() - started) * 1000, 2)
            error = str(exc)[:180]
            audit("job_finished", request_id=request_id, founder_id=founder_id,
                  operation=operation_name, status="failed", duration_ms=duration_ms,
                  error=type(exc).__name__)
            self._send(422, {"ok": False, "request_id": request_id, "error": error})
        except Exception:
            duration_ms = round((time.monotonic() - started) * 1000, 2)
            audit("job_finished", request_id=request_id, founder_id=founder_id,
                  operation=operation_name, status="internal_error", duration_ms=duration_ms)
            self._send(500, {"ok": False, "request_id": request_id, "error": "internal_error"})
        finally:
            JOB_SLOTS.release()

    def log_message(self, fmt, *args):
        # Access logs contain no authorization header or request body.
        sys.stdout.write("%s - %s\n" % (self.log_date_time_string(), fmt % args))


if __name__ == "__main__":
    print("Starting SHANZ Python Worker Runtime on port %s" % PORT, flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
