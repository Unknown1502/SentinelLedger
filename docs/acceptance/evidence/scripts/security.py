"""Phase 7 against the running API and dashboard (default rate limit)."""
import collections
import http.client
import json
import urllib.request

from common import TOKENS, alert, call, check, note, save, send, settle, sql

DB = "sentinel_hard"
spec = call("GET", "/openapi.json", token="")[1]
case = send(alert("S0 security probe", host="s0"))[1]["case_id"]
settle(case)

# ---- every operation, every identity
rows, unauth, roles = [], [], collections.defaultdict(dict)
for path, operations in spec["paths"].items():
    if not path.startswith("/api/v1"):
        continue
    for method in operations:
        url = path.replace("{case_id}", case).replace("{run_id}", "00000000-0000-0000-0000-000000000000")
        body = {} if method == "post" else None
        anonymous = call(method.upper(), url, token="", body=body)[0]
        invalid = call(method.upper(), url, token="z" * 64, body=body)[0]
        unauth.append((method, path, anonymous, invalid))
        for role in ("ingest", "viewer", "analyst"):
            roles[f"{method.upper()} {path}"][role] = call(method.upper(), url, role, body=body)[0]
check(f"all {len(unauth)} API operations refuse anonymous and invalid tokens with 401",
      all(a == 401 and i == 401 for _, _, a, i in unauth), [u for u in unauth if u[2:] != (401, 401)])
for op, result in roles.items():
    note("role matrix " + op, result)
allowed = lambda op, role: roles[op][role] != 403
check("ingest token cannot read cases, ledger or approvals", not any(allowed(o, "ingest") for o in roles if o.startswith("GET") and not o.endswith("/me")), "")
check("viewer and ingest cannot decide", not allowed("POST /api/v1/cases/{case_id}/approve", "viewer") and not allowed("POST /api/v1/cases/{case_id}/approve", "ingest"), "")
check("only admin can run the benchmark", not any(allowed("POST /api/v1/benchmark/run", r) for r in ("ingest", "viewer", "analyst")), "")
check("viewer and analyst cannot ingest", not allowed("POST /api/v1/ingest", "viewer") and not allowed("POST /api/v1/ingest", "analyst"), "")

# ---- transport and input
for name, headers in (("preflight", {"Origin": "https://attacker.example", "Access-Control-Request-Method": "POST"}),
                      ("simple request", {"Origin": "https://attacker.example"})):
    status, _, out = call("OPTIONS" if name == "preflight" else "GET", "/api/v1/cases", "viewer", headers=headers)
    check(f"CORS {name} from another origin gets no allow-origin header", not any(k.lower().startswith("access-control-allow") for k in out), status)
big = json.dumps({"source": "generic", "alert": {"title": "x" * 300_000}}).encode()
check("300 KB body is refused (413)", call("POST", "/api/v1/ingest", "ingest", raw=big)[0] == 413, len(big))
conn = http.client.HTTPConnection("127.0.0.1", 8000, timeout=20)
try:
    conn.request("POST", "/api/v1/ingest", body=iter([big[i:i + 8192] for i in range(0, len(big), 8192)]), encode_chunked=True,
                 headers={"Authorization": f"Bearer {TOKENS['ingest']}", "Content-Type": "application/json", "Transfer-Encoding": "chunked"})
    check("the same body sent chunked, without a length, is refused (413)", (s := conn.getresponse().status) == 413, s)
except ConnectionError as e:
    check("the same body sent chunked, without a length, is refused", True, f"connection closed: {type(e).__name__}")
deep = "x"
for _ in range(100):
    deep = {"a": deep}
for label, kwargs in (("100-level nesting", {"body": {"source": "generic", "alert": {"title": "d", "fields": deep}}}),
                      ("5,000 keys", {"body": {"source": "generic", "alert": {"title": "k", "fields": {f"k{i}": i for i in range(5000)}}}}),
                      ("malformed JSON", {"raw": b'{"source": "generic", "alert": {'}),
                      ("NaN", {"raw": b'{"source":"generic","alert":{"title":"n","fields":{"v":NaN}}}'}),
                      ("unknown top-level field", {"body": {"source": "generic", "alert": {"title": "u"}, "status": "CLOSED_BENIGN"}}),
                      ("unknown source", {"body": {"source": "evil", "alert": {"title": "u"}}})):
    status, body, _ = call("POST", "/api/v1/ingest", "ingest", **kwargs)
    check(f"{label} is rejected cleanly (4xx, no traceback)", 400 <= status < 500 and "Traceback" not in str(body), f"{status} {str(body)[:120]}")
for label, path in (("SQL in status filter", "/api/v1/cases?status=%27%20OR%20%271%27%3D%271"), ("SQL in case id", "/api/v1/cases/1%3BDROP%20TABLE%20cases"),
                    ("negative limit", "/api/v1/cases?limit=-1"), ("huge limit", "/api/v1/cases?limit=100000")):
    status = call("GET", path, "viewer")[0]
    check(f"{label} is rejected", status in (404, 422), status)
hostile = "'; DROP TABLE cases; --<img src=x onerror=alert(1)>"
stored = send(alert(hostile, host="<script>alert(2)</script>"))[1]["case_id"]
settle(stored)
check("SQL and HTML in alert text are stored literally; table intact",
      call("GET", f"/api/v1/cases/{stored}", "viewer")[1]["title"] == hostile and sql(DB, "select count(*) from cases")[0][0] > 0, "")
(__import__("common").A / "logs/xss_case.txt").write_text(stored)

# ---- outbound requests: URL indicators are never fetched
probe = send(alert("S1 URLs", host="s1", fields={"url": "http://169.254.169.254/latest/meta-data/", "other": "http://127.0.0.1:8099/v1", "public": "http://example.com/a"}))[1]["case_id"]
note("indicators extracted from URL fields", settle(probe)["indicators"])

status, _, headers = call("GET", "/healthz", token="")
check("no server banner; request id returned", "server" not in {k.lower() for k in headers} and "x-request-id" in {k.lower() for k in headers}, list(headers))
check("interactive API docs are off", call("GET", "/docs", token="")[0] == 404, "")
note("OpenAPI document readable without a token", call("GET", "/openapi.json", token="")[0])

# ---- rate limits (240 per minute per identity)
codes = [call("GET", "/api/v1/me", "analyst")[0] for _ in range(260)]
check("an identity is limited after 240 requests in a minute", 429 in codes and codes.index(429) <= 240, f"first 429 at request {codes.index(429) + 1 if 429 in codes else None}")
check("other identities are unaffected", call("GET", "/api/v1/me", "admin")[0] == 200, "")
codes = [call("GET", "/api/v1/me", token="q" * 64)[0] for _ in range(260)]
check("bad-token guessing is limited", 429 in codes, f"first 429 at {codes.index(429) + 1 if 429 in codes else None}")
check("a valid token still works while guessing is blocked", call("GET", "/api/v1/me", "viewer")[0] == 200, "")

# ---- dashboard server
def web(path, method="GET", headers=None, data=None):
    req = urllib.request.Request("http://127.0.0.1:3000" + path, method=method, headers=headers or {}, data=data)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}

status, h = web("/login")
check("dashboard security headers", "nonce-" in h.get("content-security-policy", "") and h.get("x-frame-options") == "DENY" and h.get("x-content-type-options") == "nosniff", h.get("content-security-policy", "")[:120])
for label, headers in (("no Origin", {}), ("another Origin", {"Origin": "https://attacker.example"}), ("cross-site fetch metadata", {"Origin": "http://127.0.0.1:3000", "Sec-Fetch-Site": "cross-site"})):
    s1 = web("/api/session", "POST", {"Content-Type": "application/json", **headers}, b'{"token":"x"}')[0]
    s2 = web("/api/sentinel/benchmark/run", "POST", {"Content-Type": "application/json", "Cookie": f"__Host-sentinel={TOKENS['admin']}", **headers}, b"{}")[0]
    check(f"CSRF: sign-in and write with {label} are refused", s1 == 403 and s2 == 403, f"{s1} {s2}")
for path in ("/api/sentinel/ingest", "/api/sentinel/openapi.json", "/api/sentinel/cases/..%2F..%2Fdocs", "/api/sentinel/../../readyz"):
    status = web(path, headers={"Cookie": f"__Host-sentinel={TOKENS['admin']}"})[0]
    check(f"relay does not reach {path}", status in (401, 403, 404, 307, 400), status)
save("18-security")
