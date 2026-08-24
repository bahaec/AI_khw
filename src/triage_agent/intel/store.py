"""Loader for the bundled offline intel fixtures.

Replace :class:`IntelStore` with real API clients (VirusTotal, MISP, a CMDB) to
run the agent against production data; the tool layer only depends on the
methods defined here.
"""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Any

import yaml

INTEL_DIR = Path(__file__).parent


def _load_yaml(name: str) -> dict[str, Any]:
    payload = yaml.safe_load((INTEL_DIR / name).read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {}


class IntelStore:
    """Read-only view over the bundled YAML fixtures."""

    def __init__(
        self,
        threat_intel: dict[str, Any] | None = None,
        assets: dict[str, Any] | None = None,
        mitre: dict[str, Any] | None = None,
    ) -> None:
        self._threat_intel = threat_intel if threat_intel is not None else _load_yaml(
            "threat_intel.yaml"
        )
        self._assets = assets if assets is not None else _load_yaml("assets.yaml")
        self._mitre = mitre if mitre is not None else _load_yaml("mitre.yaml")

    def ip(self, value: str) -> dict[str, Any] | None:
        return self._section("ips").get(value)

    def geo(self, value: str) -> dict[str, Any] | None:
        return self._section("geo").get(value)

    def domain(self, value: str) -> dict[str, Any] | None:
        return self._section("domains").get(value.lower())

    def file_hash(self, value: str) -> dict[str, Any] | None:
        return self._section("hashes").get(value.lower())

    def host(self, value: str) -> dict[str, Any] | None:
        hosts = self._assets.get("hosts") or {}
        return hosts.get(value.lower()) if isinstance(hosts, dict) else None

    def user(self, value: str) -> dict[str, Any] | None:
        users = self._assets.get("users") or {}
        return users.get(value.lower()) if isinstance(users, dict) else None

    def techniques(self) -> list[dict[str, Any]]:
        techniques = self._mitre.get("techniques") or []
        return [t for t in techniques if isinstance(t, dict)]

    def _section(self, name: str) -> dict[str, Any]:
        section = self._threat_intel.get(name) or {}
        return section if isinstance(section, dict) else {}


@functools.lru_cache(maxsize=1)
def default_store() -> IntelStore:
    return IntelStore()
