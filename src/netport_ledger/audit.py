"""Ordered change assessments built from the exact snapshots read into memory."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from .parser import SwitchSnapshot

FIELDS = ("name", "status", "vlan", "duplex", "speed", "media_type")
RANK = {"low": 1, "medium": 2, "high": 3}
REDACTED = "[redacted]"


def port_sort_key(port: str) -> tuple:
    """Sort numbered ports naturally (Gi1/0/2 before Gi1/0/10)."""
    return tuple(int(part) if part.isdigit() else part.lower()
                 for part in re.split(r"(\d+)", port))


def _severity(field: str, after: str) -> str:
    if field == "vlan":
        return "high"
    if field == "status":
        if after.lower() in {"err-disabled", "disabled", "inactive", "suspended", "suspnd"}:
            return "high"
        return "medium"
    if field in {"presence", "speed", "duplex"}:
        return "medium"
    return "low"


def _inventory(snapshot: SwitchSnapshot, redact_descriptions: bool) -> list[dict[str, str]]:
    rows = [snapshot.ports[port].to_dict()
            for port in sorted(snapshot.ports, key=port_sort_key)]
    if redact_descriptions:
        for row in rows:
            row["name"] = REDACTED if row["name"] else ""
    return rows


def build_inventory(snapshot: SwitchSnapshot, *, redact_descriptions: bool = False) -> dict[str, Any]:
    """Produce a single-capture inventory without rereading the input file."""
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": {"file": snapshot.filename, "sha256": snapshot.sha256},
        "redacted_descriptions": redact_descriptions,
        "summary": {"ports": len(snapshot.ports)},
        "inventory": _inventory(snapshot, redact_descriptions),
    }


def build_report(before: SwitchSnapshot, after: SwitchSnapshot,
                 *, redact_descriptions: bool = False) -> dict[str, Any]:
    """Compare loaded snapshots; source digests cannot drift after the read."""
    changes: list[dict[str, str]] = []
    for port in sorted(set(before.ports) | set(after.ports), key=port_sort_key):
        left, right = before.ports.get(port), after.ports.get(port)
        if left is None or right is None:
            changes.append({
                "port": port, "field": "presence",
                "before": "absent" if left is None else "present",
                "after": "present" if right is not None else "absent",
                "severity": "medium", "kind": "added" if left is None else "removed",
            })
            continue
        for field in FIELDS:
            old, new = getattr(left, field), getattr(right, field)
            if old != new:
                changes.append({
                    "port": port, "field": field,
                    "before": REDACTED if field == "name" and redact_descriptions else old,
                    "after": REDACTED if field == "name" and redact_descriptions else new,
                    "severity": _severity(field, new), "kind": "changed",
                })
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": {"before": {"file": before.filename, "sha256": before.sha256},
                   "after": {"file": after.filename, "sha256": after.sha256}},
        "redacted_descriptions": redact_descriptions,
        "summary": {"ports_before": len(before.ports), "ports_after": len(after.ports),
                    "changed_ports": len({change["port"] for change in changes}),
                    "changes": len(changes),
                    **{level: sum(change["severity"] == level for change in changes)
                       for level in ("high", "medium", "low")}},
        "changes": changes,
        "inventory_after": _inventory(after, redact_descriptions),
    }


def threshold_hit(report: dict[str, Any], level: str) -> bool:
    return level != "none" and any(
        RANK[change["severity"]] >= RANK[level] for change in report["changes"]
    )
