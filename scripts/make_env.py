"""Write .env with freshly generated secrets. Never overwrites an existing file.

    python scripts/make_env.py            # production settings: live providers, no model
    python scripts/make_env.py --demo     # simulated intelligence and model, for a demonstration
"""
import argparse
import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO = {"APP_ENV": "demo", "PROVIDER_MODE": "sim", "LLM_PROVIDER": "simulator", "SIMULATE_VT_429": "true",
        # approvals for the synthetic demonstration alerts only
        "AUTOCLOSE_PROFILES": "eval/autoclose_profiles.json"}
USERS = (("collector", "ingest"), ("vic", "viewer"), ("ana", "analyst"), ("adam", "admin"))


def render(template: str, *, demo: bool) -> str:
    values = {"POSTGRES_PASSWORD": secrets.token_hex(24), "APP_DB_PASSWORD": secrets.token_hex(24),
              "SENTINEL_API_TOKENS": ",".join(f"{n}:{r}:{secrets.token_hex(32)}" for n, r in USERS),
              **(DEMO if demo else {})}
    for key, value in values.items():
        template, found = re.subn(rf"^{key}=[^\s#]*", f"{key}={value}", template, flags=re.M)
        if found != 1:
            raise SystemExit(f".env.example has no single line for {key}")
    return template


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / ".env")
    args = parser.parse_args()
    content = render((ROOT / ".env.example").read_text(encoding="utf-8"), demo=args.demo)
    try:
        with args.out.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
    except FileExistsError:
        print(f"{args.out} already exists; move it away first", file=sys.stderr)
        return 1
    args.out.chmod(0o600)
    print(f"wrote {args.out}. Your sign-in tokens are on the SENTINEL_API_TOKENS line.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
