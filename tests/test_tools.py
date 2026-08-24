from __future__ import annotations

import pytest

from triage_agent.tools import ToolRegistry


@pytest.fixture
def registry() -> ToolRegistry:
    return ToolRegistry()


def test_specs_are_function_calling_compatible(registry: ToolRegistry) -> None:
    for spec in registry.specs():
        assert set(spec) == {"name", "description", "parameters"}
        assert spec["parameters"]["type"] == "object"
        assert spec["parameters"]["required"] == list(spec["parameters"]["properties"])


def test_ip_reputation_known_malicious(registry: ToolRegistry) -> None:
    evidence = registry.call("ip_reputation", {"ip": "198.51.100.24"})
    assert evidence.risk_score == 92
    assert "malicious" in evidence.summary


def test_ip_reputation_private_vs_unknown_external(registry: ToolRegistry) -> None:
    internal = registry.call("ip_reputation", {"ip": "10.20.4.15"})
    external = registry.call("ip_reputation", {"ip": "8.8.4.4"})
    assert internal.risk_score == 0
    assert "RFC1918" in internal.summary
    assert external.risk_score == 10


def test_domain_reputation_boosts_new_registrations(registry: ToolRegistry) -> None:
    evidence = registry.call("domain_reputation", {"domain": "updates-microsft-cdn.com"})
    assert evidence.risk_score == 98
    assert "newly registered" in evidence.summary


def test_hash_reputation_unknown_hash(registry: ToolRegistry) -> None:
    evidence = registry.call("hash_reputation", {"sha256": "f" * 64})
    assert evidence.data["verdict"] == "unknown"
    assert evidence.risk_score == 15


def test_asset_lookup_scores_criticality_and_exposure(registry: ToolRegistry) -> None:
    crown_jewel = registry.call("asset_lookup", {"host": "fin-db-01"})
    exposed = registry.call("asset_lookup", {"host": "build-agent-07"})
    unpatched = registry.call("asset_lookup", {"host": "wks-jdoe"})
    unknown = registry.call("asset_lookup", {"host": "ghost-host"})
    assert crown_jewel.risk_score == 40
    assert exposed.risk_score == 35
    assert unpatched.risk_score == 10
    assert "not in the CMDB" in unknown.summary


def test_user_context_flags_service_account(registry: ToolRegistry) -> None:
    evidence = registry.call("user_context", {"user": "svc_backup"})
    assert evidence.risk_score == 60
    assert "privileged" in evidence.summary
    assert "no MFA" in evidence.summary


def test_command_line_analysis_detects_patterns(registry: ToolRegistry) -> None:
    evidence = registry.call(
        "command_line_analysis",
        {"command_line": "powershell.exe -nop -w hidden -EncodedCommand AAA"},
    )
    assert evidence.risk_score == 45
    assert len(evidence.data["matches"]) == 2

    clean = registry.call("command_line_analysis", {"command_line": "notepad.exe report.txt"})
    assert clean.risk_score == 0


def test_mitre_lookup_maps_keywords(registry: ToolRegistry) -> None:
    evidence = registry.call("mitre_lookup", {"text": "mimikatz dumped lsass on the host"})
    ids = {t["technique_id"] for t in evidence.data["techniques"]}
    assert ids == {"T1003"}


def test_unknown_tool_and_bad_arguments(registry: ToolRegistry) -> None:
    with pytest.raises(KeyError, match="unknown tool"):
        registry.call("nope", {})
    with pytest.raises(ValueError, match="missing or empty argument 'ip'"):
        registry.call("ip_reputation", {"ip": "  "})
