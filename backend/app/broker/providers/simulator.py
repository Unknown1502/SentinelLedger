"""Labelled stand-in providers for demos and benchmarks. Every record carries simulated=True.

These answers come from the fixed table below, not from any threat-intelligence service.
"""
from app.broker.providers.base import Provider, ProviderError

MALICIOUS_IPS = {"185.220.101.5", "45.155.205.233"}
SUSPICIOUS_IPS = {"103.21.244.10"}
C2_IPS = {"45.155.205.233"}
KNOWN_EXPLOITED = {"CVE-2021-44228"}
MALICIOUS_HASHES = {  # the harmless EICAR antivirus test file
    "275a021bbfb6489e54d471899f7db9d1663fc695ec2fe2a2c4538aabf651fd0f", "44d88612fea8a8f36de82e1278abb02f",
}


class _Sim(Provider):
    simulated = True

    def __init__(self):
        super().__init__(client=None)

    @property
    def configured(self):
        return True

    def answer(self, ioc_type: str, value: str) -> tuple[str, str, int | None]:
        raise NotImplementedError

    async def fetch(self, ioc_type, value):
        verdict, observation, confidence = self.answer(ioc_type, value)
        return self.result(verdict, f"[simulated] {observation}", [self.name, value, verdict],
                           confidence=confidence)


class SimAbuseIPDB(_Sim):
    name = quota_key = "abuseipdb"
    types = ("ip",)

    def answer(self, ioc_type, value):
        if value in MALICIOUS_IPS:
            return "malicious", "abuse confidence 95/100", 95
        if value in SUSPICIOUS_IPS:
            return "suspicious", "abuse confidence 40/100", 40
        return "not_listed", "no reports", 0


class SimVulnCheckC2(_Sim):
    name, quota_key, types = "vulncheck_c2", "vulncheck", ("ip",)

    def answer(self, ioc_type, value):
        if value in C2_IPS:
            return "malicious", "listed as command-and-control infrastructure", None
        return "not_listed", "not listed as attacker infrastructure", None


class SimCisaKEV(_Sim):
    name = quota_key = "cisa_kev"
    types = ("cve",)

    def answer(self, ioc_type, value):
        if value in KNOWN_EXPLOITED:
            return "malicious", "listed as known exploited", None
        return "not_listed", "not listed as known exploited", None


class SimNVD(_Sim):
    name = quota_key = "nvd"
    types = ("cve",)

    def answer(self, ioc_type, value):
        return "info", "CVSS 10.0 CRITICAL" if value in KNOWN_EXPLOITED else "no CVSS score published", None


class SimVirusTotal(_Sim):
    name = quota_key = "virustotal"
    types = ("ip", "domain", "url", "md5", "sha1", "sha256")

    def __init__(self, rate_limited: bool = False):
        super().__init__()
        self.rate_limited = rate_limited

    async def fetch(self, ioc_type, value):
        if self.rate_limited:  # SIMULATE_VT_429
            raise ProviderError("rate_limited", status=429, retry_after=60.0)
        return await super().fetch(ioc_type, value)

    def answer(self, ioc_type, value):
        if value in MALICIOUS_HASHES or value in MALICIOUS_IPS:
            return "malicious", "flagged by engines", None
        if ioc_type in ("md5", "sha1", "sha256"):
            return "unknown", "file never seen", None
        return "clean", "no engine flagged it", None


def simulated_providers(*, simulate_vt_429: bool) -> dict[str, Provider]:
    providers = [SimAbuseIPDB(), SimVulnCheckC2(), SimCisaKEV(), SimNVD(), SimVirusTotal(simulate_vt_429)]
    return {p.name: p for p in providers}
