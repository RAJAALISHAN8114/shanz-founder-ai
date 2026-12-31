#!/usr/bin/env python3
"""SHANZ Python Worker Runtime — restricted, allowlisted execution API.

This service deliberately does NOT execute arbitrary submitted Python source.
It exposes a small set of bounded operations until a stronger per-job sandbox
is deployed. Secrets are read only from environment variables.
"""
import ast
import hashlib
import hmac
import json
import math
import os
import operator
import sys
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime, timezone

SERVICE_NAME = "shanz-python-worker-runtime"
RUNTIME_TOKEN = os.environ.get("SHANZ_RUNTIME_TOKEN", "")
PORT = int(os.environ.get("PORT", "8080"))
MAX_BODY_BYTES = 8192
MAX_TEXT_BYTES = 4096
MAX_NUMBER = 1_000_000_000_000

_BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _bounded_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Only numeric expressions are supported.")
    if not math.isfinite(float(value)) or abs(value) > MAX_NUMBER:
        raise ValueError("The result is outside the permitted range.")
    return value


def _evaluate_node(node, depth=0):
    if depth > 16:
        raise ValueError("Expression is too complex.")
    if isinstance(node, ast.Expression):
        return _evaluate_node(node.body, depth + 1)
    if isinstance(node, ast.Constant):
        return _bounded_number(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _bounded_number(_UNARY_OPS[type(node.op)](_evaluate_node(node.operand, depth + 1)))
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        left = _evaluate_node(node.left, depth + 1)
        right = _evaluate_node(node.right, depth + 1)
        if isinstance(node.op, ast.Pow) and abs(right) > 8:
            raise ValueError("Exponent is above the permitted limit.")
        return _bounded_number(_BINARY_OPS[type(node.op)](left, right))
    raise ValueError("Expression contains an unsupported operation.")


def calculate(expression):
    if not isinstance(expression, str) or not expression or len(expression) > 256:
        raise ValueError("Provide a short numeric expression.")
    tree = ast.parse(expression, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 64:
        raise ValueError("Expression is too complex.")
    return _evaluate_node(tree)


def run_operation(operation_name, payload):
    if operation_name == "python.version":
        return {"version": sys.version.split()[0], "implementation": "CPython"}
    if operation_name == "math.calculate":
        return {"result": calculate(payload.get("expression"))}
    if operation_name == "hash.sha256":
        value = payload.get("value")
        if not isinstance(value, str) or len(value.encode("utf-8")) > MAX_TEXT_BYTES:
            raise ValueError("Provide text up to 4096 bytes.")
        return {"sha256": hashlib.sha256(value.encode("utf-8")).hexdigest()}
    if operation_name == "json.validate":
        value = payload.get("value")
        if not isinstance(value, str) or len(value.encode("utf-8")) > MAX_TEXT_BYTES:
            raise ValueError("Provide JSON text up to 4096 bytes.")
        try:
            parsed = json.loads(value)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {"valid": False}
        return {"valid": True, "type": type(parsed).__name__}
    raise ValueError("Operation is not in the runtime allowlist.")


class Handler(BaseHTTPRequestHandler):
    server_version = "SHANZ-Python-Runtime/1.0"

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
                "ok": True,
                "service": SERVICE_NAME,
                "runtime": "python",
                "mode": "restricted-allowlist",
                "arbitrary_code_execution": False,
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
        authorization = self.headers.get("Authorization", "")
        supplied = authorization[7:] if authorization.startswith("Bearer ") else ""
        if not RUNTIME_TOKEN:
            self._send(503, {"ok": False, "error": "runtime_secret_not_configured", "request_id": request_id})
            return
        if not supplied or not hmac.compare_digest(supplied, RUNTIME_TOKEN):
            self._send(401, {"ok": False, "error": "unauthorized", "request_id": request_id})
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
            body = self.rfile.read(length)
            data = json.loads(body.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Request must be a JSON object.")
            operation_name = data.get("operation")
            payload = data.get("payload", {})
            if not isinstance(payload, dict):
                raise ValueError("Payload must be a JSON object.")
            result = run_operation(operation_name, payload)
            self._send(200, {"ok": True, "request_id": request_id, "operation": operation_name, "result": result})
        except (ValueError, TypeError, SyntaxError, ZeroDivisionError, OverflowError) as exc:
            self._send(400, {"ok": False, "request_id": request_id, "error": str(exc)[:180]})
        except Exception:
            self._send(500, {"ok": False, "request_id": request_id, "error": "internal_error"})

    def log_message(self, fmt, *args):
        # Avoid logging request bodies, authorization headers, or user payloads.
        sys.stdout.write("%s - %s\n" % (self.log_date_time_string(), fmt % args))


if __name__ == "__main__":
    if not RUNTIME_TOKEN:
        print("SHANZ_RUNTIME_TOKEN is required; the service will start health-only.", flush=True)
    print("Starting SHANZ Python Worker Runtime on port %s" % PORT, flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
