"""Load alerts from JSON, JSON Lines, or CSV files and normalize field names."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import Alert, Severity

FIELD_ALIASES: dict[str, str] = {
    "alert_id": "id",
    "_id": "id",
    "eventid": "id",
    "event_id": "id",
    "@timestamp": "timestamp",
    "time": "timestamp",
    "event_time": "timestamp",
    "rule": "rule_name",
    "rule_title": "rule_name",
    "signature": "rule_name",
    "title": "rule_name",
    "message": "description",
    "msg": "description",
    "source_ip": "src_ip",
    "srcip": "src_ip",
    "client_ip": "src_ip",
    "destination_ip": "dest_ip",
    "dstip": "dest_ip",
    "username": "user",
    "user_name": "user",
    "account": "user",
    "hostname": "host",
    "computer": "host",
    "device": "host",
    "process_name": "process",
    "image": "process",
    "cmdline": "command_line",
    "commandline": "command_line",
    "sha256": "file_hash",
    "hash": "file_hash",
    "dns_query": "domain",
    "query": "domain",
}

SEVERITY_ALIASES: dict[str, Severity] = {
    "informational": Severity.INFO,
    "info": Severity.INFO,
    "notice": Severity.INFO,
    "low": Severity.LOW,
    "minor": Severity.LOW,
    "medium": Severity.MEDIUM,
    "moderate": Severity.MEDIUM,
    "warning": Severity.MEDIUM,
    "high": Severity.HIGH,
    "major": Severity.HIGH,
    "critical": Severity.CRITICAL,
    "severe": Severity.CRITICAL,
    "1": Severity.LOW,
    "2": Severity.LOW,
    "3": Severity.MEDIUM,
    "4": Severity.HIGH,
    "5": Severity.CRITICAL,
}

_KNOWN_FIELDS = set(Alert.model_fields) - {"raw"}


class IngestError(ValueError):
    """Raised when an alert file cannot be parsed."""


def normalize_severity(value: Any) -> Severity:
    if isinstance(value, Severity):
        return value
    if value is None:
        return Severity.MEDIUM
    return SEVERITY_ALIASES.get(str(value).strip().lower(), Severity.MEDIUM)


def _parse_timestamp(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, int | float):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    text = str(value).strip().replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def normalize_record(record: dict[str, Any], *, fallback_id: str) -> Alert:
    """Map a raw SIEM record onto the :class:`Alert` schema."""
    mapped: dict[str, Any] = {}
    for key, value in record.items():
        if value in (None, ""):
            continue
        field = FIELD_ALIASES.get(key.strip().lower(), key.strip().lower())
        if field in _KNOWN_FIELDS and field not in mapped:
            mapped[field] = value

    mapped.setdefault("id", fallback_id)
    mapped.setdefault("rule_name", "unnamed rule")
    mapped["id"] = str(mapped["id"])
    mapped["severity"] = normalize_severity(mapped.get("severity"))
    if "timestamp" in mapped:
        try:
            mapped["timestamp"] = _parse_timestamp(mapped["timestamp"])
        except ValueError:
            mapped.pop("timestamp")
    mapped["raw"] = record
    return Alert(**mapped)


def _records_from_text(text: str, path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return [dict(row) for row in csv.DictReader(text.splitlines())]
    if suffix == ".jsonl" or suffix == ".ndjson":
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    payload = json.loads(text)
    if isinstance(payload, dict):
        for container in ("alerts", "events", "results", "hits", "data"):
            inner = payload.get(container)
            if isinstance(inner, list):
                return [dict(item) for item in inner]
        return [payload]
    if isinstance(payload, list):
        return [dict(item) for item in payload]
    raise IngestError(f"{path}: unsupported JSON payload of type {type(payload).__name__}")


def load_alerts(path: str | Path) -> list[Alert]:
    """Load and normalize every alert in ``path`` (a file or a directory)."""
    target = Path(path)
    if target.is_dir():
        files: Iterable[Path] = sorted(
            p
            for p in target.iterdir()
            if p.suffix.lower() in {".json", ".jsonl", ".ndjson", ".csv"}
        )
    elif target.is_file():
        files = [target]
    else:
        raise IngestError(f"{target}: no such file or directory")

    alerts: list[Alert] = []
    for file in files:
        try:
            records = _records_from_text(file.read_text(encoding="utf-8"), file)
        except json.JSONDecodeError as exc:
            raise IngestError(f"{file}: invalid JSON ({exc.msg} at line {exc.lineno})") from exc
        for index, record in enumerate(records, start=1):
            alerts.append(normalize_record(record, fallback_id=f"{file.stem}-{index}"))
    return alerts
