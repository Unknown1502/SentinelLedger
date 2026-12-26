"""Run the labelled benchmark against a database and write JSON and Markdown reports.

    python eval/run_benchmark.py --database-url postgresql+asyncpg://user:pass@host:5432/db
    python eval/run_benchmark.py --llm configured      # use LLM_PROVIDER etc. from the environment

Threat intelligence is always simulated. Benchmark cases never appear in the live views.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import httpx  # noqa: E402
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver  # noqa: E402

from app.config import Settings  # noqa: E402
from app.db.migrate import checkpoint_dsn  # noqa: E402
from app.db.models import BenchmarkRun  # noqa: E402
from app.db.session import make_engine, make_sessionmaker  # noqa: E402
from app.services import benchmark  # noqa: E402
from app.services.llm import make_llm  # noqa: E402


async def run(args) -> int:
    overrides = {"database_url": args.database_url} if args.database_url else {}
    settings = Settings(**overrides)
    if settings.app_env == "production":
        print("refusing to run: APP_ENV=production (set APP_ENV=demo)", file=sys.stderr)
        return 2
    engine = make_engine(settings.database_url)
    db = make_sessionmaker(engine)
    try:
        async with AsyncPostgresSaver.from_conn_string(checkpoint_dsn(settings.database_url)) as saver, \
                httpx.AsyncClient() as client:
            investigator = skeptic = None
            if args.llm == "configured":
                investigator = make_llm(settings.llm_provider, settings.investigator_model, settings, client)
                skeptic = make_llm(settings.skeptic_provider or settings.llm_provider,
                                   settings.skeptic_model or settings.investigator_model, settings, client)
                if investigator is None or skeptic is None:
                    print("--llm configured needs LLM_PROVIDER to be set", file=sys.stderr)
                    return 2
            run_id = await benchmark.start(db, "cli")
            await benchmark.execute(db, saver, settings, run_id, investigator=investigator, skeptic=skeptic)
        async with db() as s:
            record = await s.get(BenchmarkRun, run_id)
            if record.status != "COMPLETED":
                print(f"benchmark failed: {record.error}", file=sys.stderr)
                return 1
            results = record.results
    finally:
        await engine.dispose()

    args.out.mkdir(parents=True, exist_ok=True)
    stem = args.out / f"benchmark-{args.llm}"
    stem.with_suffix(".json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    markdown = benchmark.render_markdown(results)
    stem.with_suffix(".md").write_text(markdown, encoding="utf-8")
    print(markdown)
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--database-url", help="defaults to DATABASE_URL")
    parser.add_argument("--llm", choices=("simulator", "configured"), default="simulator")
    parser.add_argument("--out", type=Path, default=ROOT / "eval" / "reports")
    args = parser.parse_args()
    factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    raise SystemExit(asyncio.run(run(args), loop_factory=factory))


if __name__ == "__main__":
    main()
