"""Small, obviously synthetic alert builders for tests."""


def wazuh(**over):
    base = {
        "timestamp": "2026-12-27T10:00:00.000+0000",
        "id": "1798365600.1234",
        "rule": {"id": "5710", "level": 5, "description": "sshd: Attempt to login using a non-existent user",
                 "groups": ["syslog", "sshd", "authentication_failed"]},
        "agent": {"id": "001", "name": "web-01"},
        "data": {"srcip": "185.220.101.5", "srcuser": "admin"},
        "full_log": "Failed password for invalid user admin from 185.220.101.5 port 4222 ssh2",
    }
    return {**base, **over}


def sigma(**over):
    base = {"timestamp": "2026-12-27T10:00:00Z", "id": "sig-1", "title": "Suspicious PowerShell download",
            "level": "high", "fields": {"Computer": "ws-07", "User": "bob", "CommandLine": "powershell -nop"}}
    return {**base, **over}


def generic(**over):
    base = {"event_id": "g-1", "timestamp": "2026-12-27T10:00:00Z", "title": "Nightly backup job finished",
            "severity": "low", "host": "db-01", "user": "backup", "rule_id": "bk-1", "fields": {"exit": 0}}
    return {**base, **over}
