"""Enrichment tools the agent may call.

Every tool is a pure function of ``(IntelStore, arguments) -> Evidence`` so the
agent loop stays deterministic and testable. Tools are exposed to the LLM as
JSON-schema function definitions via :meth:`ToolRegistry.specs`.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .intel import IntelStore, default_store
from .models import Evidence, MitreTechnique, Observable

ToolFn = Callable[[IntelStore, dict[str, Any]], Evidence]

SUSPICIOUS_COMMAND_PATTERNS: tuple[tuple[str, str, int], ...] = (
    (r"-enc(odedcommand)?\b", "base64-encoded PowerShell command", 30),
    (r"downloadstring|invoke-webrequest|curl\s+http", "in-memory payload download", 25),
    (r"vssadmin\s+delete|wbadmin\s+delete", "shadow copy deletion (ransomware pattern)", 40),
    (r"lsass|sekurlsa|procdump", "credential dumping against LSASS", 40),
    (r"schtasks\s+/create|new-scheduledtask", "scheduled-task persistence", 20),
    (r"net\s+user\s+/add|net\s+localgroup\s+administrators", "account manipulation", 25),
    (r"nmap|masscan", "network scanning tool", 15),
    (r"-nop\b|-w\s+hidden|-windowstyle\s+hidden", "hidden/no-profile execution flags", 15),
)

_VERDICT_FALLBACK_SCORE = {"malicious": 90, "suspicious": 55, "benign": 5}


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    fn: ToolFn

    def spec(self) -> dict[str, Any]:
        """OpenAI/Anthropic-compatible function schema."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": self.parameters,
                "required": list(self.parameters),
            },
        }


def _string_arg(arguments: dict[str, Any], name: str) -> str:
    value = arguments.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing or empty argument {name!r}")
    return value.strip()


def _score_from_record(record: dict[str, Any]) -> int:
    score = record.get("score")
    if isinstance(score, int | float):
        return max(0, min(100, int(score)))
    verdict = str(record.get("verdict", "")).lower()
    return _VERDICT_FALLBACK_SCORE.get(verdict, 0)


def _is_private(value: str) -> bool:
    try:
        return ipaddress.ip_address(value).is_private
    except ValueError:
        return False


def ip_reputation(store: IntelStore, arguments: dict[str, Any]) -> Evidence:
    ip = _string_arg(arguments, "ip")
    observable = Observable(type="ip", value=ip)
    record = store.ip(ip)
    if record:
        labels = ", ".join(record.get("labels", [])) or "no labels"
        return Evidence(
            tool="ip_reputation",
            observable=observable,
            summary=f"{ip} is known-{record.get('verdict', 'unknown')} ({labels})",
            risk_score=_score_from_record(record),
            data=dict(record),
        )
    if _is_private(ip):
        return Evidence(
            tool="ip_reputation",
            observable=observable,
            summary=f"{ip} is an internal RFC1918 address with no intel hits",
            risk_score=0,
            data={"verdict": "internal", "score": 0},
        )
    return Evidence(
        tool="ip_reputation",
        observable=observable,
        summary=f"{ip} is an external address with no intel hits (unknown)",
        risk_score=10,
        data={"verdict": "unknown", "score": 10},
    )


def geoip(store: IntelStore, arguments: dict[str, Any]) -> Evidence:
    ip = _string_arg(arguments, "ip")
    observable = Observable(type="ip", value=ip)
    record = store.geo(ip)
    if not record:
        return Evidence(
            tool="geoip",
            observable=observable,
            summary=f"no geolocation data for {ip}",
            risk_score=0,
            data={},
        )
    location = f"{record.get('city', '?')}, {record.get('country', '?')}"
    org = record.get("org", "unknown org")
    return Evidence(
        tool="geoip",
        observable=observable,
        summary=f"{ip} geolocates to {location} ({org}, {record.get('asn', 'unknown ASN')})",
        risk_score=0,
        data=dict(record),
    )


def domain_reputation(store: IntelStore, arguments: dict[str, Any]) -> Evidence:
    domain = _string_arg(arguments, "domain")
    observable = Observable(type="domain", value=domain)
    record = store.domain(domain)
    if not record:
        return Evidence(
            tool="domain_reputation",
            observable=observable,
            summary=f"{domain} has no intel hits (unknown)",
            risk_score=10,
            data={"verdict": "unknown"},
        )
    score = _score_from_record(record)
    age = record.get("registered_days_ago")
    notes = []
    if isinstance(age, int):
        notes.append(f"registered {age}d ago")
        if age < 30:
            score = min(100, score + 10)
            notes.append("newly registered domain")
    labels = ", ".join(record.get("labels", [])) or "no labels"
    detail = "; ".join([labels, *notes])
    return Evidence(
        tool="domain_reputation",
        observable=observable,
        summary=f"{domain} is known-{record.get('verdict', 'unknown')} ({detail})",
        risk_score=score,
        data=dict(record),
    )


def hash_reputation(store: IntelStore, arguments: dict[str, Any]) -> Evidence:
    file_hash = _string_arg(arguments, "sha256")
    observable = Observable(type="sha256", value=file_hash)
    record = store.file_hash(file_hash)
    if not record:
        return Evidence(
            tool="hash_reputation",
            observable=observable,
            summary=f"{file_hash[:12]}… is unknown to the intel platform",
            risk_score=15,
            data={"verdict": "unknown"},
        )
    labels = ", ".join(record.get("labels", [])) or "no labels"
    ratio = record.get("detection_ratio", "n/a")
    return Evidence(
        tool="hash_reputation",
        observable=observable,
        summary=(
            f"{file_hash[:12]}… is known-{record.get('verdict', 'unknown')} "
            f"({labels}; detections {ratio})"
        ),
        risk_score=_score_from_record(record),
        data=dict(record),
    )


def asset_lookup(store: IntelStore, arguments: dict[str, Any]) -> Evidence:
    host = _string_arg(arguments, "host")
    observable = Observable(type="host", value=host)
    record = store.host(host)
    if not record:
        return Evidence(
            tool="asset_lookup",
            observable=observable,
            summary=f"{host} is not in the CMDB (unmanaged or stale inventory)",
            risk_score=15,
            data={},
        )
    criticality = str(record.get("criticality", "unknown")).lower()
    score = {"critical": 40, "high": 25, "medium": 10, "low": 0}.get(criticality, 5)
    if record.get("internet_exposed"):
        score += 10
    if str(record.get("patch_level", "")).startswith("behind"):
        score += 10
    return Evidence(
        tool="asset_lookup",
        observable=observable,
        summary=(
            f"{host} is a {criticality}-criticality {record.get('role', 'asset')} "
            f"owned by {record.get('owner', 'unknown')}"
            + (", internet-exposed" if record.get("internet_exposed") else "")
        ),
        risk_score=min(100, score),
        data=dict(record),
    )


def user_context(store: IntelStore, arguments: dict[str, Any]) -> Evidence:
    user = _string_arg(arguments, "user")
    observable = Observable(type="user", value=user)
    record = store.user(user)
    if not record:
        return Evidence(
            tool="user_context",
            observable=observable,
            summary=f"{user} is not in the identity directory",
            risk_score=20,
            data={},
        )
    score = 0
    notes: list[str] = [str(record.get("type", "account"))]
    if record.get("privileged"):
        score += 30
        notes.append("privileged")
    if record.get("mfa_enrolled") is False:
        score += 15
        notes.append("no MFA")
    if record.get("interactive_logon_expected") is False:
        score += 15
        notes.append("interactive logon not expected")
    return Evidence(
        tool="user_context",
        observable=observable,
        summary=f"{user} is a {', '.join(notes)} account in {record.get('department', '?')}",
        risk_score=min(100, score),
        data=dict(record),
    )


def command_line_analysis(store: IntelStore, arguments: dict[str, Any]) -> Evidence:
    command = _string_arg(arguments, "command_line")
    observable = Observable(type="command_line", value=command[:120])
    lowered = command.lower()
    hits: list[str] = []
    score = 0
    for pattern, label, weight in SUSPICIOUS_COMMAND_PATTERNS:
        if re.search(pattern, lowered):
            hits.append(label)
            score += weight
    summary = (
        "command line shows " + "; ".join(hits)
        if hits
        else "command line has no known suspicious patterns"
    )
    return Evidence(
        tool="command_line_analysis",
        observable=observable,
        summary=summary,
        risk_score=min(100, score),
        data={"matches": hits},
    )


def mitre_lookup(store: IntelStore, arguments: dict[str, Any]) -> Evidence:
    text = _string_arg(arguments, "text").lower()
    matches: list[MitreTechnique] = []
    for technique in store.techniques():
        keywords = technique.get("keywords") or []
        if any(str(keyword).lower() in text for keyword in keywords):
            matches.append(
                MitreTechnique(
                    technique_id=str(technique["technique_id"]),
                    name=str(technique["name"]),
                    tactic=str(technique["tactic"]),
                )
            )
    labels = ", ".join(f"{m.technique_id} {m.name}" for m in matches) or "none"
    return Evidence(
        tool="mitre_lookup",
        observable=Observable(type="text", value=text[:120]),
        summary=f"mapped ATT&CK techniques: {labels}",
        risk_score=10 * len(matches),
        data={"techniques": [m.model_dump() for m in matches]},
    )


class ToolRegistry:
    """Name -> :class:`Tool` mapping plus dispatch bookkeeping."""

    def __init__(self, store: IntelStore | None = None, tools: list[Tool] | None = None) -> None:
        self.store = store or default_store()
        selected = DEFAULT_TOOLS if tools is None else tools
        self._tools: dict[str, Tool] = {tool.name: tool for tool in selected}

    def __contains__(self, name: object) -> bool:
        return name in self._tools

    def names(self) -> list[str]:
        return sorted(self._tools)

    def specs(self) -> list[dict[str, Any]]:
        return [self._tools[name].spec() for name in self.names()]

    def call(self, name: str, arguments: dict[str, Any]) -> Evidence:
        tool = self._tools.get(name)
        if tool is None:
            raise KeyError(f"unknown tool {name!r}; available: {', '.join(self.names())}")
        return tool.fn(self.store, arguments)


DEFAULT_TOOLS: list[Tool] = [
    Tool(
        name="ip_reputation",
        description="Look up threat-intel reputation for an IPv4/IPv6 address.",
        parameters={"ip": {"type": "string", "description": "IP address to look up"}},
        fn=ip_reputation,
    ),
    Tool(
        name="geoip",
        description="Geolocate an IP address and return country, city, ASN and org.",
        parameters={"ip": {"type": "string", "description": "IP address to geolocate"}},
        fn=geoip,
    ),
    Tool(
        name="domain_reputation",
        description="Look up threat-intel reputation and registration age for a domain.",
        parameters={"domain": {"type": "string", "description": "Domain name to look up"}},
        fn=domain_reputation,
    ),
    Tool(
        name="hash_reputation",
        description="Look up threat-intel reputation for a SHA-256 file hash.",
        parameters={"sha256": {"type": "string", "description": "SHA-256 hash of the file"}},
        fn=hash_reputation,
    ),
    Tool(
        name="asset_lookup",
        description="Return CMDB context for a host: criticality, role, owner, exposure.",
        parameters={"host": {"type": "string", "description": "Hostname to look up"}},
        fn=asset_lookup,
    ),
    Tool(
        name="user_context",
        description="Return identity context for an account: privilege, type, MFA status.",
        parameters={"user": {"type": "string", "description": "Username to look up"}},
        fn=user_context,
    ),
    Tool(
        name="command_line_analysis",
        description="Flag known-suspicious patterns in a process command line.",
        parameters={
            "command_line": {"type": "string", "description": "Full process command line"}
        },
        fn=command_line_analysis,
    ),
    Tool(
        name="mitre_lookup",
        description="Map free text (rule name, description) to MITRE ATT&CK techniques.",
        parameters={"text": {"type": "string", "description": "Text to map to ATT&CK"}},
        fn=mitre_lookup,
    ),
]
