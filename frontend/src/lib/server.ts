import type { NextRequest } from "next/server";

/** Server-only settings. The API token lives in an HttpOnly cookie that page scripts cannot read. */
export const apiUrl = () => (process.env.API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export const secureCookie = () => process.env.COOKIE_SECURE !== "false";

// The __Host- prefix requires the Secure attribute, so it is dropped when that is switched off.
export const cookieName = () => (secureCookie() ? "__Host-sentinel" : "sentinel");

export const cookieOptions = () => ({
  httpOnly: true,
  secure: secureCookie(),
  sameSite: "strict" as const,
  path: "/",
});

/** Reject state-changing requests that did not come from this site's own pages. */
export function sameOrigin(request: NextRequest): boolean {
  const site = request.headers.get("sec-fetch-site");
  if (site && site !== "same-origin") return false;
  const origin = request.headers.get("origin");
  if (!origin) return false;
  try {
    return new URL(origin).host === request.headers.get("host");
  } catch {
    return false;
  }
}

/** Read a request body, giving up (null) as soon as it passes the limit. */
export async function readLimited(request: Request, limit: number): Promise<string | null> {
  if (Number(request.headers.get("content-length") ?? 0) > limit) return null;
  const reader = request.body?.getReader();
  if (!reader) return "";
  const chunks: Uint8Array[] = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return Buffer.concat(chunks).toString("utf8");
    size += value.byteLength;
    if (size > limit) {
      await reader.cancel();
      return null;
    }
    chunks.push(value);
  }
}

export const failure = (status: number, code: string, message: string) =>
  Response.json({ error: { code, message, request_id: null } }, { status });
