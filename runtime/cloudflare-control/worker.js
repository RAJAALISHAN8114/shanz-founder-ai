const FOUNDER_USER_ID = "51fb05d1-d483-435e-afce-5deca2713b49";
const ALLOWED_ORIGINS = new Set([
  "https://royal-math-c1d4.rajaalishansafeer118.workers.dev",
  "https://cold-cake-0c07.rajaalishansafeer118.workers.dev"
]);
const ALLOWED_OPERATIONS = new Set([
  "python.version",
  "math.calculate",
  "hash.sha256",
  "json.validate"
]);
const MAX_BODY_BYTES = 8192;

function responseJson(data, status = 200, origin = null) {
  const headers = new Headers({
    "content-type": "application/json; charset=utf-8",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff"
  });
  if (origin && ALLOWED_ORIGINS.has(origin)) {
    headers.set("access-control-allow-origin", origin);
    headers.set("vary", "Origin");
    headers.set("access-control-allow-credentials", "false");
  }
  return new Response(JSON.stringify(data), { status, headers });
}

function corsPreflight(origin) {
  if (!origin || !ALLOWED_ORIGINS.has(origin)) {
    return new Response(null, { status: 403 });
  }
  return new Response(null, {
    status: 204,
    headers: {
      "access-control-allow-origin": origin,
      "access-control-allow-methods": "GET, POST, OPTIONS",
      "access-control-allow-headers": "Authorization, Content-Type",
      "access-control-max-age": "600",
      "vary": "Origin"
    }
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const origin = request.headers.get("Origin");
    if (origin && !ALLOWED_ORIGINS.has(origin)) {
      return responseJson({ ok: false, error: "origin_not_allowed" }, 403);
    }
    if (request.method === "OPTIONS") {
      return corsPreflight(origin);
    }

    if (url.pathname === "/health" && request.method === "GET") {
      try {
        const base = (env.PYTHON_RUNTIME_URL || "").replace(/\/+$/, "");
        if (!base) return responseJson({ ok: false, control: "cloudflare", error: "runtime_url_missing" }, 503, origin);
        const upstream = await fetch(base + "/health", { signal: AbortSignal.timeout(8000) });
        const data = await upstream.json();
        return responseJson({ ok: upstream.ok, control: "cloudflare", runtime: data }, upstream.ok ? 200 : 502, origin);
      } catch {
        return responseJson({ ok: false, control: "cloudflare", error: "runtime_unreachable" }, 502, origin);
      }
    }

    if (url.pathname !== "/v1/run" || request.method !== "POST") {
      return responseJson({ ok: false, error: "not_found" }, 404, origin);
    }

    const authorization = request.headers.get("Authorization") || "";
    if (!authorization.startsWith("Bearer ")) {
      return responseJson({ ok: false, error: "founder_auth_required" }, 401, origin);
    }

    try {
      const authResponse = await fetch(env.SUPABASE_URL.replace(/\/+$/, "") + "/auth/v1/user", {
        method: "GET",
        headers: {
          "apikey": env.SUPABASE_PUBLISHABLE_KEY,
          "authorization": authorization
        },
        signal: AbortSignal.timeout(8000)
      });
      if (!authResponse.ok) {
        return responseJson({ ok: false, error: "founder_auth_invalid" }, 401, origin);
      }
      const user = await authResponse.json();
      if (!user || user.id !== FOUNDER_USER_ID) {
        return responseJson({ ok: false, error: "founder_only" }, 403, origin);
      }
    } catch {
      return responseJson({ ok: false, error: "auth_service_unavailable" }, 502, origin);
    }

    const contentType = (request.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase();
    if (contentType !== "application/json") {
      return responseJson({ ok: false, error: "application_json_required" }, 415, origin);
    }
    const declaredLength = Number(request.headers.get("Content-Length") || "0");
    if (declaredLength > MAX_BODY_BYTES) {
      return responseJson({ ok: false, error: "request_too_large" }, 413, origin);
    }

    let body;
    try {
      const raw = await request.text();
      if (new TextEncoder().encode(raw).byteLength > MAX_BODY_BYTES) {
        return responseJson({ ok: false, error: "request_too_large" }, 413, origin);
      }
      body = JSON.parse(raw);
    } catch {
      return responseJson({ ok: false, error: "invalid_json" }, 400, origin);
    }

    if (!body || typeof body !== "object" || Array.isArray(body) ||
        !ALLOWED_OPERATIONS.has(body.operation) ||
        !body.payload || typeof body.payload !== "object" || Array.isArray(body.payload)) {
      return responseJson({ ok: false, error: "operation_not_allowed" }, 400, origin);
    }

    const runtimeBase = (env.PYTHON_RUNTIME_URL || "").replace(/\/+$/, "");
    if (!runtimeBase || !env.PYTHON_RUNTIME_TOKEN) {
      return responseJson({ ok: false, error: "runtime_not_configured" }, 503, origin);
    }

    const requestId = crypto.randomUUID();
    try {
      const upstream = await fetch(runtimeBase + "/v1/run", {
        method: "POST",
        headers: {
          "content-type": "application/json",
          "authorization": "Bearer " + env.PYTHON_RUNTIME_TOKEN,
          "x-shanz-request-id": requestId
        },
        body: JSON.stringify({ operation: body.operation, payload: body.payload }),
        signal: AbortSignal.timeout(15000)
      });
      const responseText = await upstream.text();
      return new Response(responseText, {
        status: upstream.status,
        headers: {
          "content-type": "application/json; charset=utf-8",
          "cache-control": "no-store",
          "x-content-type-options": "nosniff",
          ...(origin ? { "access-control-allow-origin": origin, "vary": "Origin" } : {})
        }
      });
    } catch {
      return responseJson({ ok: false, error: "runtime_unavailable", request_id: requestId }, 502, origin);
    }
  }
};
