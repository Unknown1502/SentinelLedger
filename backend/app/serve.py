"""`python -m app.serve`: run the API. Uses a selector event loop on Windows, which psycopg needs."""
import asyncio
import os
import sys

import uvicorn

from app.main import create_app


def main() -> None:
    config = uvicorn.Config(
        create_app(), host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")),
        access_log=False, server_header=False, proxy_headers=False)
    server = uvicorn.Server(config)
    factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    asyncio.run(server.serve(), loop_factory=factory)
    if not server.started:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
