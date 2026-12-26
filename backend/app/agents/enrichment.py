"""Stage 2, deterministic: gather evidence through the broker (FR-007). No model.

Each inner list is a requirement: at least one of its providers must answer, or the case cannot auto-close.
"""
import asyncio
import uuid

_HASH_LIKE = [["virustotal"]]
REQUIRED = {
    "ip": [["abuseipdb"], ["vulncheck_c2"]],
    "cve": [["vulncheck_kev", "cisa_kev"], ["vulncheck_nvd", "nvd"]],
    "md5": _HASH_LIKE, "sha1": _HASH_LIKE, "sha256": _HASH_LIKE, "domain": _HASH_LIKE, "url": _HASH_LIKE,
}
OPTIONAL = {"ip": ["virustotal"]}
STOP_AT_FIRST = {("vulncheck_nvd", "nvd")}  # both describe the same record; the second is only a fallback


async def _one(broker, indicator: dict, case_id) -> tuple[list[dict], bool]:
    kind, value = indicator["type"], indicator["value"]
    records, unmet = [], False
    for group in REQUIRED.get(kind, []):
        answered = False
        for name in group:
            if name not in broker.providers:
                continue
            record = await broker.lookup(name, kind, value, case_id)
            records.append(record)
            answered = answered or not record["degraded"]
            if answered and tuple(group) in STOP_AT_FIRST:
                break
        unmet = unmet or not answered
    # Scarce quota: corroborate only an address that is flagged, or that a required source could not judge.
    if any(r["degraded"] or r["verdict"] in ("malicious", "suspicious") for r in records):
        for name in OPTIONAL.get(kind, []):
            if name in broker.providers:
                records.append(await broker.lookup(name, kind, value, case_id))
    return records, unmet


async def enrich(broker, bundle: dict) -> dict:
    case_id = uuid.UUID(bundle["case_id"])
    external = [i for i in bundle["indicators"] if i["scope"] == "external"]  # SEC-013
    gate = asyncio.Semaphore(4)

    async def bounded(indicator):
        async with gate:
            return await _one(broker, indicator, case_id)

    results = await asyncio.gather(*(bounded(i) for i in external))
    records = [record for found, _ in results for record in found]
    return {
        "records": records,
        "degraded_sources": sorted({r["provider"] for r in records if r["degraded"]}),
        "critical_degraded": any(unmet for _, unmet in results),
    }
