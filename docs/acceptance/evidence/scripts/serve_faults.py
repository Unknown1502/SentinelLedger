"""Run the real API with provider responses INJECTED at the HTTP boundary. No request leaves this machine.

Run with cwd = src/backend. Mode is read from ../../provider_mode.txt for every outbound provider request.
"""
import asyncio
import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path.cwd()))
A = Path(__file__).resolve().parents[1]
REAL = httpx.AsyncClient


class Transport(httpx.AsyncBaseTransport):
    def __init__(self):
        self.local = httpx.AsyncHTTPTransport()

    async def handle_async_request(self, request):
        if request.url.host in ("127.0.0.1", "localhost"):
            return await self.local.handle_async_request(request)
        mode = (A / "provider_mode.txt").read_text().strip()
        with open(A / "logs" / "outbound.jsonl", "a", encoding="utf-8") as log:
            log.write(json.dumps({"at": time.time(), "mode": mode, "method": request.method, "url": str(request.url)}) + "\n")
        if mode == "timeout":
            raise httpx.ReadTimeout("injected", request=request)
        if mode == "hang":
            await asyncio.sleep(30)
        if mode == "429":
            return httpx.Response(429, headers={"Retry-After": "120"}, request=request)
        if mode in ("500", "401"):
            return httpx.Response(int(mode), request=request)
        if mode == "badjson":
            return httpx.Response(200, content=b"<html>maintenance</html>", request=request)
        body = ({"data": []} if request.url.host == "api.vulncheck.com" else
                {"data": {"abuseConfidenceScore": 0, "totalReports": 0}})
        return httpx.Response(200, json=body, request=request)


class Client(REAL):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("transport", Transport())
        super().__init__(*args, **kwargs)


httpx.AsyncClient = Client
from app import serve  # noqa: E402

serve.main()
