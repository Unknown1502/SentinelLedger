# Third-party notices

SentinelLedger installs the components below from public registries at the locked versions. No third-party source code is copied into this repository, and no starter template was used. Licences are as each package declares them; the licence texts ship with the packages.

## Components with copyleft, attribution or unstated terms

Check these first before redistributing built artefacts.

| Package | Declared licence |
|---|---|
| @img/sharp-libvips-darwin-arm64 | LGPL-3.0-or-later |
| @img/sharp-libvips-darwin-x64 | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-arm | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-arm64 | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-ppc64 | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-riscv64 | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-s390x | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-x64 | LGPL-3.0-or-later |
| @img/sharp-libvips-linuxmusl-arm64 | LGPL-3.0-or-later |
| @img/sharp-libvips-linuxmusl-x64 | LGPL-3.0-or-later |
| @img/sharp-wasm32 | Apache-2.0 AND LGPL-3.0-or-later AND MIT |
| @img/sharp-win32-arm64 | Apache-2.0 AND LGPL-3.0-or-later |
| @img/sharp-win32-ia32 | Apache-2.0 AND LGPL-3.0-or-later |
| @img/sharp-win32-x64 | Apache-2.0 AND LGPL-3.0-or-later |
| caniuse-lite | CC-BY-4.0 |
| certifi | MPL-2.0 |
| lightningcss | MPL-2.0 |
| lightningcss-android-arm64 | MPL-2.0 |
| lightningcss-darwin-arm64 | MPL-2.0 |
| lightningcss-darwin-x64 | MPL-2.0 |
| lightningcss-freebsd-x64 | MPL-2.0 |
| lightningcss-linux-arm-gnueabihf | MPL-2.0 |
| lightningcss-linux-arm64-gnu | MPL-2.0 |
| lightningcss-linux-arm64-musl | MPL-2.0 |
| lightningcss-linux-x64-gnu | MPL-2.0 |
| lightningcss-linux-x64-musl | MPL-2.0 |
| lightningcss-win32-arm64-msvc | MPL-2.0 |
| lightningcss-win32-x64-msvc | MPL-2.0 |
| meteorjson | MPL-2.0 AND (Apache-2.0 OR MIT) |
| psycopg | LGPL-3.0-only |
| psycopg-binary | LGPL-3.0-only |
| psycopg-pool | LGPL-3.0-only |

## A dependency that may look unfamiliar

`meteorjson` is [Trail of Bits' temporary drop-in fork of `orjson`](https://github.com/trailofbits/meteorjson), published after unpatched vulnerabilities in `orjson` were [disclosed on 10 December 2026](https://blog.trailofbits.com/2026/12/10/unpatched-critical-vulnerabilities-in-orjson/). The LangGraph packages this project uses declare it. `orjson` itself is not installed. Checked on 28 December 2026.

## Services and data

| Service or data | Used for | Status in this project | Terms to note |
|---|---|---|---|
| NIST NVD API 2.0 | CVE severity | Live verified | This product uses data from the NVD API but is not endorsed or certified by the NVD |
| CISA Known Exploited Vulnerabilities | CVE exploitation status | Live verified | Published by CISA under CC0 1.0 |
| AbuseIPDB API | IP reputation | Adapter only, never called live | AbuseIPDB terms and daily quota |
| VulnCheck API | CVE and C2 intelligence | Adapter only, never called live | VulnCheck terms |
| VirusTotal public API | Optional hash, domain, URL lookups | Adapter only, never called live, off by default | The public API may not be used commercially or in workflows that contribute no new files |
| Anthropic API | Optional model provider | Adapter only, never called live | Anthropic commercial terms |

## Models, tools and images

| Component | Used for | Licence | Distributed here |
|---|---|---|---|
| Qwen2.5-7B-Instruct | Local model benchmark | Apache-2.0 | No |
| Ollama | Serving that model locally | MIT | No |
| PostgreSQL 17 | Database | PostgreSQL Licence | No (official image or local install) |
| `python:3.12-slim`, `node:22-alpine`, `postgres:17-alpine` | Container base images | Various; see each image | No |
| Lucide icons (`lucide-react`) | Dashboard icons | ISC | Installed package |

## Data in this repository

The alerts in `eval/` were written for this project. They are synthetic. Hostnames and users are invented; IP addresses and file hashes are illustrative values, including the public EICAR test-file hash.

## Authorship tools

The code and documents were written with AI assistance (Claude Code).

## Backend, runtime

| Package | Version | Licence |
|---|---|---|
| alembic | 1.20.1 | MIT |
| annotated-doc | 0.0.7 | MIT |
| annotated-types | 0.8.0 | MIT |
| anthropic | 2.25.0 | Apache-2.0 |
| anyio | 4.16.0 | MIT |
| asyncpg | 0.32.0 | Apache-2.0 |
| certifi | 2026.11.20 | MPL-2.0 |
| charset-normalizer | 3.5.3 | MIT |
| click | 8.5.1 | BSD-3-Clause |
| distro | 1.9.0 | Apache License, Version 2.0 |
| docstring-parser | 0.18.0 | MIT |
| fastapi | 0.168.5 | MIT |
| greenlet | 3.5.6 | MIT AND PSF-2.0 |
| h11 | 0.16.0 | MIT |
| httpcore | 1.0.9 | BSD-3-Clause |
| httpcore2 | 2.18.2 | BSD-3-Clause |
| httptools | 0.9.0 | MIT |
| httpx | 0.29.0 | BSD-3-Clause |
| httpx2 | 2.18.2 | BSD-3-Clause |
| httpx2-jsfetch | 1.0 | BSD-3-Clause |
| idna | 3.22 | BSD-3-Clause |
| jiter | 0.21.0 | MIT |
| jsonpatch | 1.49 | BSD-3-Clause |
| jsonpointer | 3.13 | BSD-3-Clause |
| langchain-core | 1.9.6 | MIT |
| langchain-protocol | 0.0.22 | MIT |
| langgraph | 1.3.6 | MIT |
| langgraph-checkpoint | 4.4.2 | MIT |
| langgraph-checkpoint-postgres | 3.3.0 | MIT |
| langgraph-prebuilt | 1.2.0 | MIT |
| langgraph-sdk | 0.4.17 | MIT |
| langsmith | 0.18.3 | MIT |
| mako | 1.4.3 | MIT |
| markupsafe | 3.0.4 | BSD-3-Clause |
| meteorjson | 3.13.0 | MPL-2.0 AND (Apache-2.0 OR MIT) |
| opentelemetry-api | 1.46.2 | Apache-2.0 |
| ormsgpack | 1.13.1 | Apache-2.0 OR MIT |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| psycopg | 3.3.11 | LGPL-3.0-only |
| psycopg-binary | 3.3.11 | LGPL-3.0-only |
| psycopg-pool | 3.3.4 | LGPL-3.0-only |
| pydantic | 2.14.4 | MIT |
| pydantic-core | 2.50.5 | MIT |
| pydantic-settings | 2.16.4 | MIT |
| python-dotenv | 1.2.5 | BSD-3-Clause |
| pyyaml | 6.0.5 | MIT |
| requests | 2.34.2 | Apache-2.0 |
| requests-toolbelt | 1.0.0 | Apache 2.0 |
| sniffio | 1.3.1 | MIT OR Apache-2.0 |
| sqlalchemy | 2.1.10 | MIT |
| starlette | 1.11.2 | BSD-3-Clause |
| tenacity | 9.2.1 | Apache-2.0 |
| truststore | 0.10.5 | MIT |
| typing-extensions | 4.16.0 | PSF-2.0 |
| typing-inspection | 0.4.5 | MIT |
| tzdata | 2026.6 | Apache-2.0 |
| urllib3 | 2.8.1 | MIT |
| uuid-utils | 1.3.0 | BSD-3-Clause |
| uvicorn | 0.58.0 | BSD-3-Clause |
| uvloop | 0.24.0 | Apache Software License OR MIT License |
| watchfiles | 1.3.0 | MIT |
| websockets | 17.4 | BSD-3-Clause |
| xxhash | 4.1.0 | BSD-2-Clause |
| zstandard | 0.26.0 | BSD-3-Clause |

## Backend, tests only

| Package | Version | Licence |
|---|---|---|
| colorama | 0.4.6 | BSD License |
| iniconfig | 2.3.1 | MIT |
| pluggy | 1.7.0 | MIT |
| pygments | 2.21.1 | BSD-2-Clause |
| pytest | 9.2.0 | MIT |
| pytest-asyncio | 1.5.0 | Apache-2.0 |

## Dashboard, runtime

| Package | Version | Licence |
|---|---|---|
| @emnapi/runtime | 1.11.3 | MIT |
| @img/colour | 1.1.0 | MIT |
| @img/sharp-darwin-arm64 | 0.35.6 | Apache-2.0 |
| @img/sharp-darwin-x64 | 0.35.6 | Apache-2.0 |
| @img/sharp-freebsd-wasm32 | 0.35.6 | Apache-2.0 |
| @img/sharp-libvips-darwin-arm64 | 1.3.5 | LGPL-3.0-or-later |
| @img/sharp-libvips-darwin-x64 | 1.3.5 | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-arm | 1.3.5 | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-arm64 | 1.3.5 | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-ppc64 | 1.3.5 | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-riscv64 | 1.3.5 | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-s390x | 1.3.5 | LGPL-3.0-or-later |
| @img/sharp-libvips-linux-x64 | 1.3.5 | LGPL-3.0-or-later |
| @img/sharp-libvips-linuxmusl-arm64 | 1.3.5 | LGPL-3.0-or-later |
| @img/sharp-libvips-linuxmusl-x64 | 1.3.5 | LGPL-3.0-or-later |
| @img/sharp-linux-arm | 0.35.6 | Apache-2.0 |
| @img/sharp-linux-arm64 | 0.35.6 | Apache-2.0 |
| @img/sharp-linux-ppc64 | 0.35.6 | Apache-2.0 |
| @img/sharp-linux-riscv64 | 0.35.6 | Apache-2.0 |
| @img/sharp-linux-s390x | 0.35.6 | Apache-2.0 |
| @img/sharp-linux-x64 | 0.35.6 | Apache-2.0 |
| @img/sharp-linuxmusl-arm64 | 0.35.6 | Apache-2.0 |
| @img/sharp-linuxmusl-x64 | 0.35.6 | Apache-2.0 |
| @img/sharp-wasm32 | 0.35.6 | Apache-2.0 AND LGPL-3.0-or-later AND MIT |
| @img/sharp-webcontainers-wasm32 | 0.35.6 | Apache-2.0 |
| @img/sharp-win32-arm64 | 0.35.6 | Apache-2.0 AND LGPL-3.0-or-later |
| @img/sharp-win32-ia32 | 0.35.6 | Apache-2.0 AND LGPL-3.0-or-later |
| @img/sharp-win32-x64 | 0.35.6 | Apache-2.0 AND LGPL-3.0-or-later |
| @next/env | 16.5.3 | MIT |
| @next/safe-image-optimization | 0.0.5 | MIT |
| @next/safe-image-optimization-darwin-arm64 | 0.0.5 | MIT |
| @next/safe-image-optimization-darwin-x64 | 0.0.5 | MIT |
| @next/safe-image-optimization-freebsd-wasm | 0.0.5 | MIT |
| @next/safe-image-optimization-linux-arm64-gnu | 0.0.5 | MIT |
| @next/safe-image-optimization-linux-arm64-musl | 0.0.5 | MIT |
| @next/safe-image-optimization-linux-riscv64-gnu | 0.0.5 | MIT |
| @next/safe-image-optimization-linux-x64-gnu | 0.0.5 | MIT |
| @next/safe-image-optimization-linux-x64-musl | 0.0.5 | MIT |
| @next/safe-image-optimization-webcontainers-wasm | 0.0.5 | MIT |
| @next/safe-image-optimization-win32-arm64-msvc | 0.0.5 | MIT |
| @next/safe-image-optimization-win32-x64-msvc | 0.0.5 | MIT |
| @next/swc-darwin-arm64 | 16.5.3 | MIT |
| @next/swc-darwin-x64 | 16.5.3 | MIT |
| @next/swc-linux-arm64-gnu | 16.5.3 | MIT |
| @next/swc-linux-arm64-musl | 16.5.3 | MIT |
| @next/swc-linux-x64-gnu | 16.5.3 | MIT |
| @next/swc-linux-x64-musl | 16.5.3 | MIT |
| @next/swc-win32-arm64-msvc | 16.5.3 | MIT |
| @next/swc-win32-x64-msvc | 16.5.3 | MIT |
| @playwright/test | 1.66.1 | Apache-2.0 |
| @swc/helpers | 0.5.24 | Apache-2.0 |
| @tanstack/react-table | 8.21.3 | MIT |
| @tanstack/table-core | 8.21.3 | MIT |
| @types/react | 19.3.4 | MIT |
| baseline-browser-mapping | 2.11.46 | Apache-2.0 |
| caniuse-lite | 1.0.30001835 | CC-BY-4.0 |
| client-only | 0.0.1 | MIT |
| csstype | 3.2.4 | MIT |
| detect-libc | 2.1.2 | Apache-2.0 |
| lucide-react | 1.96.0 | ISC |
| nanoid | 3.3.20 | MIT |
| next | 16.5.3 | MIT |
| picocolors | 1.1.1 | ISC |
| playwright | 1.66.1 | Apache-2.0 |
| playwright-core | 1.66.1 | Apache-2.0 |
| postcss | 8.5.23 | MIT |
| react | 19.3.1 | MIT |
| react-dom | 19.3.1 | MIT |
| scheduler | 0.28.0 | MIT |
| semver | 7.8.6 | ISC |
| sharp | 0.35.6 | Apache-2.0 |
| source-map-js | 1.3.0 | BSD-3-Clause |
| styled-jsx | 5.1.6 | MIT |
| tslib | 2.9.1 | 0BSD |

## Dashboard, build and tests only

| Package | Version | Licence |
|---|---|---|
| @alloc/quick-lru | 5.3.0 | MIT |
| @emnapi/core | 1.11.3 | MIT |
| @emnapi/runtime | 1.11.3 | MIT |
| @emnapi/wasi-threads | 1.2.3 | MIT |
| @jridgewell/gen-mapping | 0.3.13 | MIT |
| @jridgewell/remapping | 2.3.5 | MIT |
| @jridgewell/resolve-uri | 3.1.3 | MIT |
| @jridgewell/sourcemap-codec | 1.6.0 | MIT |
| @jridgewell/trace-mapping | 0.3.31 | MIT |
| @napi-rs/wasm-runtime | 1.2.2 | MIT |
| @tailwindcss/node | 4.3.5 | MIT |
| @tailwindcss/oxide | 4.3.5 | MIT |
| @tailwindcss/oxide-android-arm64 | 4.3.5 | MIT |
| @tailwindcss/oxide-darwin-arm64 | 4.3.5 | MIT |
| @tailwindcss/oxide-darwin-x64 | 4.3.5 | MIT |
| @tailwindcss/oxide-freebsd-x64 | 4.3.5 | MIT |
| @tailwindcss/oxide-linux-arm-gnueabihf | 4.3.5 | MIT |
| @tailwindcss/oxide-linux-arm64-gnu | 4.3.5 | MIT |
| @tailwindcss/oxide-linux-arm64-musl | 4.3.5 | MIT |
| @tailwindcss/oxide-linux-x64-gnu | 4.3.5 | MIT |
| @tailwindcss/oxide-linux-x64-musl | 4.3.5 | MIT |
| @tailwindcss/oxide-wasm32-wasi | 4.3.5 | MIT |
| @tailwindcss/oxide-win32-arm64-msvc | 4.3.5 | MIT |
| @tailwindcss/oxide-win32-x64-msvc | 4.3.5 | MIT |
| @tailwindcss/postcss | 4.3.5 | MIT |
| @tybys/wasm-util | 0.10.3 | MIT |
| @types/node | 22.20.8 | MIT |
| @types/react-dom | 19.3.0 | MIT |
| enhanced-resolve | 5.27.3 | MIT |
| graceful-fs | 4.2.12 | BlueOak-1.0.0 |
| jiti | 2.7.0 | MIT |
| lightningcss | 1.33.0 | MPL-2.0 |
| lightningcss-android-arm64 | 1.33.0 | MPL-2.0 |
| lightningcss-darwin-arm64 | 1.33.0 | MPL-2.0 |
| lightningcss-darwin-x64 | 1.33.0 | MPL-2.0 |
| lightningcss-freebsd-x64 | 1.33.0 | MPL-2.0 |
| lightningcss-linux-arm-gnueabihf | 1.33.0 | MPL-2.0 |
| lightningcss-linux-arm64-gnu | 1.33.0 | MPL-2.0 |
| lightningcss-linux-arm64-musl | 1.33.0 | MPL-2.0 |
| lightningcss-linux-x64-gnu | 1.33.0 | MPL-2.0 |
| lightningcss-linux-x64-musl | 1.33.0 | MPL-2.0 |
| lightningcss-win32-arm64-msvc | 1.33.0 | MPL-2.0 |
| lightningcss-win32-x64-msvc | 1.33.0 | MPL-2.0 |
| magic-string | 1.5.3 | MIT |
| postcss | 8.5.35 | MIT |
| tailwindcss | 4.3.5 | MIT |
| tapable | 2.3.6 | MIT |
| tslib | 2.8.1 | 0BSD |
| typescript | 5.9.3 | Apache-2.0 |
| undici-types | 6.21.0 | MIT |
