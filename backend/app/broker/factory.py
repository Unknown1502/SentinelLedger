"""Assemble the broker for the configured mode. Live and simulated providers are never mixed."""
import httpx

from app.broker.providers.live import (
    NVD, AbuseIPDB, CisaKEV, VirusTotal, VulnCheckC2, VulnCheckKEV, VulnCheckNVD,
)
from app.broker.providers.simulator import simulated_providers
from app.broker.quota_broker import Limit, QuotaBroker


def limits_for(settings) -> dict[str, Limit]:
    nvd_window = settings.nvd_per_30s or (50 if settings.nvd_api_key.get_secret_value() else 5)
    return {
        "virustotal": Limit(windows=((settings.virustotal_per_minute, 60),), per_day=settings.virustotal_per_day),
        "abuseipdb": Limit(per_day=settings.abuseipdb_per_day),
        "vulncheck": Limit(windows=((settings.vulncheck_per_minute, 60),)),
        "nvd": Limit(windows=((nvd_window, 30),)),
    }


def live_providers(settings, client: httpx.AsyncClient) -> dict:
    vulncheck = settings.vulncheck_api_token.get_secret_value()
    providers = [
        AbuseIPDB(client, settings.abuseipdb_api_key.get_secret_value()),
        VulnCheckKEV(client, vulncheck), VulnCheckC2(client, vulncheck), VulnCheckNVD(client, vulncheck),
        VirusTotal(client, settings.virustotal_api_key.get_secret_value(), settings.virustotal_terms_acknowledged),
    ]
    if settings.enable_nvd:
        providers.append(NVD(client, settings.nvd_api_key.get_secret_value()))
    if settings.enable_cisa_kev:
        providers.append(CisaKEV(client))
    return {p.name: p for p in providers}


def build_broker(db, settings, client: httpx.AsyncClient, *, namespace: str | None = None) -> QuotaBroker:
    """`namespace="sim"` forces simulated providers (used by benchmark runs)."""
    mode = namespace or settings.provider_mode
    providers = (simulated_providers(simulate_vt_429=settings.simulate_vt_429) if mode == "sim"
                 else live_providers(settings, client))
    return QuotaBroker(db, providers, limits_for(settings), namespace=mode)
