import { NextRequest, NextResponse } from "next/server";
import { apiUrl, cookieName, cookieOptions, failure, readLimited, sameOrigin } from "@/lib/server";

/** A narrow relay to the API: listed resources only, with the token added on the server. */
const RESOURCES = new Set(["approvals", "benchmark", "cases", "me", "providers", "quota-health", "stats"]);
const SEGMENT = /^[A-Za-z0-9_-]{1,64}$/;

type Context = { params: Promise<{ path: string[] }> };

async function relay(request: NextRequest, context: Context) {
  const { path } = await context.params;
  const readiness = path.length === 1 && path[0] === "readyz";
  if (!path.every((s) => SEGMENT.test(s)) || !(readiness || RESOURCES.has(path[0]))) {
    return failure(404, "not_found", "Unknown resource.");
  }
  if (request.method !== "GET" && !sameOrigin(request)) {
    return failure(403, "forbidden", "Cross-site request refused.");
  }
  const token = request.cookies.get(cookieName())?.value;
  if (!token) return failure(401, "unauthorized", "Sign in to continue.");

  const body = request.method === "POST" ? await readLimited(request, 16_384) : undefined;
  if (body === null) return failure(413, "payload_too_large", "Request is too large.");

  const prefix = readiness ? "" : "/api/v1";
  let upstream: Response;
  try {
    upstream = await fetch(`${apiUrl()}${prefix}/${path.join("/")}${request.nextUrl.search}`, {
      method: request.method,
      body: body || undefined,
      headers: { Authorization: `Bearer ${token}`, ...(body ? { "Content-Type": "application/json" } : {}) },
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(30_000),
    });
  } catch {
    return failure(502, "upstream_unavailable", "The API cannot be reached.");
  }
  const response = new NextResponse(await upstream.text(), {
    status: upstream.status,
    headers: {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      "X-Request-ID": upstream.headers.get("x-request-id") ?? "",
    },
  });
  if (upstream.status === 401) response.cookies.set(cookieName(), "", { ...cookieOptions(), maxAge: 0 });
  return response;
}

export const GET = relay;
export const POST = relay;
