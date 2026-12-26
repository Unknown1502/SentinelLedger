"""Real provider adapters. Endpoints verified against official docs on 2026-12-27 (docs/09)."""
import base64
import time

from app.broker.providers.base import Provider, ProviderError, ProviderResult, seg


class AbuseIPDB(Provider):
    name = quota_key = "abuseipdb"
    types = ("ip",)

    def request(self, ioc_type, value):
        return ("https://api.abuseipdb.com/api/v2/check", {"Key": self.key, "Accept": "application/json"},
                {"ipAddress": value, "maxAgeInDays": "90"})

    def parse(self, ioc_type, value, body):
        data = body["data"]
        score, reports = int(data["abuseConfidenceScore"]), int(data["totalReports"])
        verdict = "malicious" if score >= 75 else "suspicious" if score >= 25 else "clean" if reports else "not_listed"
        return self.result(verdict, f"abuse confidence {score}/100 from {reports} report(s) in 90 days", data,
                           confidence=score, source_timestamp=data.get("lastReportedAt"))


class _VulnCheck(Provider):
    quota_key = "vulncheck"
    index = ""
    param = "cve"

    def request(self, ioc_type, value):
        return (f"https://api.vulncheck.com/v3/index/{self.index}",
                {"Authorization": f"Bearer {self.key}", "Accept": "application/json"}, {self.param: value})

    def rows(self, body) -> list:
        data = body["data"]
        if not isinstance(data, list):
            raise ValueError("data is not a list")
        return data


class VulnCheckKEV(_VulnCheck):
    name, index, types = "vulncheck_kev", "vulncheck-kev", ("cve",)

    def parse(self, ioc_type, value, body):
        rows = self.rows(body)
        if not rows:
            return self.result("not_listed", "not in VulnCheck KEV", rows)
        row = rows[0]
        return self.result("malicious", f"known exploited: {row.get('vulnerabilityName', value)}", row,
                           source_timestamp=row.get("date_added"))


class VulnCheckC2(_VulnCheck):
    name, index, types, param = "vulncheck_c2", "vulncheck-c2", ("ip",), "ip"

    def parse(self, ioc_type, value, body):
        rows = [r for r in self.rows(body) if r.get("ip") == value]
        if body["data"] and not rows:  # unrecognised filters return the whole index
            raise ValueError("response is not filtered by ip")
        if not rows:
            return self.result("not_listed", "not in VulnCheck C2 intelligence", rows)
        classes = sorted({c for r in rows for c in r.get("classifications", [])})
        return self.result("malicious", f"attacker infrastructure: {', '.join(classes)}", rows,
                           source_timestamp=rows[0].get("last_seen"))


def _cve_summary(cve: dict) -> str:
    for key in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
        metrics = cve.get("metrics", {}).get(key)
        if metrics:
            data = metrics[0]["cvssData"]
            severity = data.get("baseSeverity") or metrics[0].get("baseSeverity") or "unrated"
            return f"CVSS {data['baseScore']} {severity}"
    return "no CVSS score published"


class VulnCheckNVD(_VulnCheck):
    name, index, types = "vulncheck_nvd", "nist-nvd2", ("cve",)

    def parse(self, ioc_type, value, body):
        rows = [r for r in self.rows(body) if r.get("id") == value]
        if not rows:
            return self.result("not_listed", "CVE not found in NVD data", body["data"][:1])
        return self.result("info", _cve_summary(rows[0]), rows[0], source_timestamp=rows[0].get("lastModified"))


class NVD(Provider):
    name = quota_key = "nvd"
    types = ("cve",)

    @property
    def configured(self):
        return True  # usable without a key at a lower limit

    def request(self, ioc_type, value):
        headers = {"apiKey": self.key} if self.key else {}
        return "https://services.nvd.nist.gov/rest/json/cves/2.0", headers, {"cveId": value}

    def parse(self, ioc_type, value, body):
        if int(body["totalResults"]) == 0:
            return self.result("not_listed", "CVE not found in NVD", value)
        cve = body["vulnerabilities"][0]["cve"]
        if cve["id"] != value:
            raise ValueError("unexpected CVE in response")
        return self.result("info", _cve_summary(cve), cve, source_timestamp=cve.get("lastModified"))


class CisaKEV(Provider):
    """Public feed, no key. The whole catalogue is downloaded and kept in memory for an hour."""
    name = quota_key = "cisa_kev"
    types = ("cve",)
    max_body = 20_000_000
    _ttl = 3600

    def __init__(self, client, key=""):
        super().__init__(client, key)
        self._index, self._loaded = {}, 0.0

    @property
    def configured(self):
        return True

    def request(self, ioc_type, value):
        return "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json", {}, {}

    async def fetch(self, ioc_type, value) -> ProviderResult:
        if not self._index or time.monotonic() - self._loaded > self._ttl:
            url, headers, params = self.request(ioc_type, value)
            _, body = await self.get_json(url, headers, params)
            try:
                index = {v["cveID"]: v for v in body["vulnerabilities"]}
            except (KeyError, TypeError):
                raise ProviderError("bad_response") from None
            if not index:
                raise ProviderError("bad_response")
            self._index, self._loaded = index, time.monotonic()
        row = self._index.get(value)
        if row is None:
            return self.result("not_listed", "not in CISA KEV", [value, "absent"])
        return self.result("malicious", f"known exploited: {row.get('vulnerabilityName', value)}", row,
                           source_timestamp=row.get("dateAdded"))


class VirusTotal(Provider):
    name = quota_key = "virustotal"
    types = ("ip", "domain", "url", "md5", "sha1", "sha256")

    def __init__(self, client, key="", acknowledged=False):
        super().__init__(client, key)
        self.acknowledged = acknowledged

    @property
    def configured(self):
        # The free API may not be used commercially or in non-contributing workflows (docs/09).
        return bool(self.key) and self.acknowledged

    def request(self, ioc_type, value):
        if ioc_type == "url":
            path = "urls/" + base64.urlsafe_b64encode(value.encode()).decode().rstrip("=")
        else:
            collection = {"ip": "ip_addresses", "domain": "domains"}.get(ioc_type, "files")
            path = f"{collection}/{seg(value)}"
        return f"https://www.virustotal.com/api/v3/{path}", {"x-apikey": self.key}, {}

    def parse(self, ioc_type, value, body):
        stats = body["data"]["attributes"]["last_analysis_stats"]
        bad, odd = int(stats["malicious"]), int(stats["suspicious"])
        total = sum(int(v) for v in stats.values())
        verdict = "malicious" if bad >= 3 else "suspicious" if bad or odd else "clean" if total else "unknown"
        return self.result(verdict, f"{bad} malicious / {odd} suspicious of {total} engines", stats)

    def not_found(self, ioc_type, value):
        return self.result("unknown", "never seen by VirusTotal", [value, "not_found"])
