"""Cloudflare Python Worker adapter for the restricted SHANZ expression runtime."""
import ast
import json
from workers import WorkerEntrypoint, Response

MAX_EXPR = 4000
MAX_NODES = 160

BINOPS = {
    ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b,
    ast.FloorDiv: lambda a, b: a // b, ast.Mod: lambda a, b: a % b,
    ast.Pow: lambda a, b: a ** b,
}
UNARY = {ast.UAdd: lambda a: +a, ast.USub: lambda a: -a, ast.Not: lambda a: not a}
COMPARE = {
    ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b,
    ast.Lt: lambda a, b: a < b, ast.LtE: lambda a, b: a <= b,
    ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
}

class Rejected(ValueError):
    pass

def interpret(node, budget):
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
            raise Rejected("Exponent operation exceeds safe limit.")
        result = BINOPS[type(node.op)](left, right)
        if isinstance(result, (str, list, tuple)) and len(result) > 10000:
            raise Rejected("Result is too large.")
        return result
    if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY:
        return UNARY[type(node.op)](interpret(node.operand, budget))
    if isinstance(node, ast.Compare) and all(type(op) in COMPARE for op in node.ops):
        left = interpret(node.left, budget)
        for op, comp in zip(node.ops, node.comparators):
            right = interpret(comp, budget)
            if not COMPARE[type(op)](left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
        values = [interpret(x, budget) for x in node.values]
        return all(values) if isinstance(node.op, ast.And) else any(values)
    raise Rejected("Unsupported expression syntax.")

def run_expression(expression):
    if not isinstance(expression, str) or not expression.strip() or len(expression) > MAX_EXPR:
        raise Rejected("Provide a non-empty expression within the size limit.")
    tree = ast.parse(expression, mode="eval")
    result = interpret(tree, [0])
    json.dumps(result)
    return result

class Default(WorkerEntrypoint):
    async def fetch(self, request):
        if request.method == "GET" and request.url.endswith("/health"):
            return Response.json({"ok": True, "runtime": "shanz-python-runtime", "mode": "allowlisted-expression-only"})
        if request.method != "POST" or not request.url.endswith("/v1/execute"):
            return Response.json({"ok": False, "error": "Not found"}, status=404)
        token = self.env.SHANZ_RUNTIME_TOKEN
        if not token:
            return Response.json({"ok": False, "error": "Runtime token is not configured"}, status=503)
        if request.headers.get("Authorization") != "Bearer " + token:
            return Response.json({"ok": False, "error": "Unauthorized"}, status=401)
        try:
            raw_length = request.headers.get("Content-Length")
            if raw_length and int(raw_length) > 8192:
                raise Rejected("Request body is too large.")
            data = await request.json()
            if not isinstance(data, dict) or data.get("operation") != "python.expression":
                raise Rejected("Operation is not allowlisted.")
            result = run_expression(data.get("expression"))
            return Response.json({"ok": True, "operation": "python.expression", "result": result})
        except Exception as exc:
            return Response.json({"ok": False, "error": str(exc)[:300]}, status=400)
