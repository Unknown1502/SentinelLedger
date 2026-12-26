import { NextRequest, NextResponse } from "next/server";
import { apiUrl, cookieName, cookieOptions, failure, readLimited, sameOrigin } from "@/lib/server";

export async function POST(request: NextRequest) {
  if (!sameOrigin(request)) return failure(403, "forbidden", "Cross-site request refused.");
  const text = await readLimited(request, 4096); // unauthenticated, so bounded before parsing
  if (text === null) return failure(413, "payload_too_large", "Request is too large.");
  let body: { token?: unknown } | null = null;
  try {
    body = JSON.parse(text);
  } catch {
    body = null; // refused below like any other bad token
  }
  const token: unknown = body?.token;
  if (typeof token !== "string" || token.length < 32 || token.length > 512 || /\s/.test(token)) {
    return failure(401, "unauthorized", "That token was not accepted.");
  }
  let upstream: Response;
  try {
    upstream = await fetch(`${apiUrl()}/api/v1/me`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
  } catch {
    return failure(502, "upstream_unavailable", "The API cannot be reached. Check that it is running.");
  }
  if (upstream.status === 429) return failure(429, "rate_limited", "Too many attempts. Wait a minute.");
  if (!upstream.ok) return failure(401, "unauthorized", "That token was not accepted.");
  const me = await upstream.json();
  if (me.role === "ingest") {
    return failure(403, "forbidden", "Ingest tokens send alerts. Sign in with a viewer, analyst or admin token.");
  }
  const response = NextResponse.json(me);
  response.cookies.set(cookieName(), token, { ...cookieOptions(), maxAge: 8 * 60 * 60 });
  return response;
}

export async function DELETE(request: NextRequest) {
  if (!sameOrigin(request)) return failure(403, "forbidden", "Cross-site request refused.");
  const response = NextResponse.json({ signedOut: true });
  response.cookies.set(cookieName(), "", { ...cookieOptions(), maxAge: 0 });
  return response;
}
