from __future__ import annotations

import json
from pathlib import Path

import pytest

from triage_agent.ingest import IngestError, load_alerts, normalize_record, normalize_severity
from triage_agent.models import Severity


def test_normalize_record_maps_vendor_aliases() -> None:
    alert = normalize_record(
        {
            "alert_id": 7,
            "@timestamp": "2026-08-21T02:14:33Z",
            "rule": "Suspicious logon",
            "severity": "CRITICAL",
            "srcip": "198.51.100.24",
            "username": "svc_backup",
            "computer": "fin-db-01",
            "cmdline": "whoami",
            "msg": "hello",
        },
        fallback_id="fallback",
    )
    assert alert.id == "7"
    assert alert.severity is Severity.CRITICAL
    assert (alert.src_ip, alert.user, alert.host) == ("198.51.100.24", "svc_backup", "fin-db-01")
    assert alert.command_line == "whoami"
    assert alert.description == "hello"
    assert alert.timestamp.year == 2026
    assert alert.raw["alert_id"] == 7


def test_normalize_record_uses_fallbacks_and_ignores_unknown_fields() -> None:
    alert = normalize_record({"weird_vendor_field": "x"}, fallback_id="file-3")
    assert alert.id == "file-3"
    assert alert.rule_name == "unnamed rule"
    assert alert.severity is Severity.MEDIUM
    assert alert.raw == {"weird_vendor_field": "x"}


def test_normalize_record_tolerates_bad_timestamp() -> None:
    alert = normalize_record({"time": "not-a-date"}, fallback_id="a")
    assert alert.timestamp is not None


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("informational", Severity.INFO),
        ("Warning", Severity.MEDIUM),
        ("4", Severity.HIGH),
        (None, Severity.MEDIUM),
        ("nonsense", Severity.MEDIUM),
    ],
)
def test_normalize_severity(value: object, expected: Severity) -> None:
    assert normalize_severity(value) is expected


def test_load_alerts_bundled_samples() -> None:
    alerts = load_alerts(Path("src/triage_agent/samples/alerts.json"))
    assert len(alerts) == 6
    assert alerts[0].id == "ALRT-1001"


def test_load_alerts_csv_and_jsonl(tmp_path: Path) -> None:
    csv_file = tmp_path / "alerts.csv"
    csv_file.write_text("alert_id,rule,severity,srcip\nA1,Port scan,high,203.0.113.77\n")
    jsonl_file = tmp_path / "alerts.jsonl"
    jsonl_file.write_text(
        '{"alert_id": "B1", "rule": "Beacon"}\n{"alert_id": "B2", "rule": "Exfil"}\n'
    )

    assert [a.id for a in load_alerts(csv_file)] == ["A1"]
    assert [a.id for a in load_alerts(jsonl_file)] == ["B1", "B2"]
    assert {a.id for a in load_alerts(tmp_path)} == {"A1", "B1", "B2"}


def test_load_alerts_unwraps_container_key(tmp_path: Path) -> None:
    file = tmp_path / "wrapped.json"
    file.write_text(json.dumps({"alerts": [{"alert_id": "C1", "rule": "x"}]}))
    assert [a.id for a in load_alerts(file)] == ["C1"]


def test_load_alerts_reports_bad_json(tmp_path: Path) -> None:
    file = tmp_path / "broken.json"
    file.write_text("{not json")
    with pytest.raises(IngestError, match="broken.json"):
        load_alerts(file)


def test_load_alerts_missing_path(tmp_path: Path) -> None:
    with pytest.raises(IngestError, match="no such file"):
        load_alerts(tmp_path / "nope.json")
