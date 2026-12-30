#!/usr/bin/env python3
"""Minimal, allowlisted Python execution prototype for SHANZ TECH.

This is deliberately NOT a general-purpose Python sandbox. It interprets a
small expression language and never calls eval(), exec(), subprocess, or
network/file APIs.
"""
from __future__ import annotations

import ast
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MAX_BODY = 8_192
MAX_EXPR = 4_000
MAX_NODES = 160
TOKEN = os.environ.get("SHANZ_RUNTIME_TOKEN", "")

BINOPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.FloorDiv: lambda a, b: a // b,
    ast.Mod: lambda a, b: a % b,
    ast.Pow: lambda a, b: a ** b,
}
UNARY = {ast.UAdd: lambda a: +a, ast.USub: lambda a: -a, ast.Not: lambda a: not a}
COMPARE = {
    ast.Eq: lambda a, b: a == b,
    ast.NotEq: lambda a, b: a != b,
    ast.Lt: lambda a, b: a < b,
    ast.LtE: lambda a, b: a <= b,
    ast.Gt: lambda a, b: a > b,
    ast.GtE: lambda a, b: a >= b,
}


class Rejected(ValueError):
    pass


def interpret(node: ast.AST, budget: list[int]) -> Any:
    budget[0] += 1
    if budget[0] > MAX_NODES:
        raise Rejected("Expression is too complex.")

    if isinstance(node, ast.Expression):
        return interpret(node.body, budget)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float, str, bool, type(None)):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        values = [interpret(x, budget) for x in node.elts]
        return values if isinstance(node, ast.List) else tuple(values)
    if isinstance(node, ast.Dict):
        return {interpret(k, budget): interpret(v, budget) for k, v in zip(node.keys, node.values)}
    if isinstance(node, ast.BinOp) and type(node.op) in BINOPS:
        left, right = interpret(node.left, budget), interpret(node.right, budget)
        if isinstance(node.op, ast.Pow) and (abs(right) > 8 or abs(left) > 10**6):
            raise Rejected("Exponent operation exceeds the safe limit.")
        result = BINOPS[type(node.op)](left, right)
        if isinstance(result, (str, list, tuple)) and len(result) > 10_000:
            raise Rejected("Result is too large.")
        return result
    if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY:
        return UNARY[type(node.op)](interpret(node.operand, budget))
    if isinstance(node, ast.Compare) and all(type(op) in COMPARE for op in node.ops):
        left = interpret(node.left, budget)
        for op, comparator in zip(node.ops, node.comparators):
            right = interpret(comparator, budget)
            if not COMPARE[type(op)](left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
        values = [interpret(x, budget) for x in node.values]
        return all(values) if isinstance(node.op, ast.And) else any(values)
    raise Rejected(f"Unsupported syntax: {type(node).__name__}")


def execute_expression(expression: str) -> Any:
    if not isinstance(expression, str) or not expression.strip() or len(expression) > MAX_EXPR:
        raise Rejected("Provide a non-empty expression within the size limit.")
    try:
        tree = ast.parse(expression, mode="eval")
        result = interpret(tree, [0])
        json.dumps(result)  # Ensure response is JSON serializable.
        return result
    except (SyntaxError, TypeError, ValueError, OverflowError, ZeroDivisionError) as exc:
        raise Rejected(str(exc) or "Expression could not be evaluated.") from exc


class Handler(BaseHTTPRequestHandler):
    server_version = "ShanzPythonRuntime/0.1"

    def respond(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/health":
            self.respond(200, {"ok": True, "runtime": "shanz-python-prototype", "mode": "allowlisted-expression-only"})
        else:
            self.respond(404, {"ok": False, "error": "Not found"})

    def do_POST(self) -> None:
        if self.path != "/v1/execute":
            self.respond(404, {"ok": False, "error": "Not found"})
            return
        if not TOKEN:
            self.respond(503, {"ok": False, "error": "Runtime token is not configured"})
            return
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            self.respond(401, {"ok": False, "error": "Unauthorized"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > MAX_BODY:
                raise Rejected("Request body size is invalid.")
            data = json.loads(self.rfile.read(length))
            if data.get("operation") != "python.expression":
                raise Rejected("Operation is not allowlisted.")
            result = execute_expression(data.get("expression"))
            self.respond(200, {"ok": True, "operation": "python.expression", "result": result})
        except (Rejected, json.JSONDecodeError, AttributeError) as exc:
            self.respond(400, {"ok": False, "error": str(exc)})

    def log_message(self, fmt: str, *args: Any) -> None:
        # Avoid logging task bodies or authorization headers.
        super().log_message(fmt, *args)


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("Set SHANZ_RUNTIME_TOKEN before starting the server.")
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
