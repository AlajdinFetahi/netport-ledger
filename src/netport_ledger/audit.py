"""Build deterministic read-only change assessments between snapshots."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .parser import SwitchPort

FIELDS = ("name", "status", "vlan", "duplex", "speed", "media_type")
RANK = {"info": 0, "low": 1, "medium": 2, "high": 3}


def _severity(field: str, before: str | None, after: str | None) -> str:
    if field == "presence":
        return "medium"
    if field == "vlan":
        return "high"
    if field == "status":
        severe = ("err-disabled", "disabled", "inactive", "suspended")
        if any(s in (after or "").lower() for s in severe):
            return "high"
        return "medium"
    if field in ("speed", "duplex"):
        return "medium"
    return "low"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_report(before: dict[str, SwitchPort], after: dict[str, SwitchPort],
                 before_path: Path, after_path: Path) -> dict[str, Any]:
    changes: list[dict[str, Any]] = []
    for port in sorted(set(before) | set(after)):
        left, right = before.get(port), after.get(port)
        if left is None or right is None:
            kind = "added" if left is None else "removed"
            changes.append({"port": port, "field": "presence", "before": "absent" if left is None else "present",
                            "after": "present" if right else "absent", "severity": _severity("presence", None, None),
                            "kind": kind})
            continue
        for field in FIELDS:
            old, new = getattr(left, field), getattr(right, field)
            if old != new:
                changes.append({"port": port, "field": field, "before": old,
                                "after": new, "severity": _severity(field, old, new), "kind": "changed"})
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": {"before": {"file": before_path.name, "sha256": sha256_file(before_path)},
                   "after": {"file": after_path.name, "sha256": sha256_file(after_path)}},
        "summary": {"ports_before": len(before), "ports_after": len(after),
                    "changed_ports": len({x["port"] for x in changes}), "changes": len(changes),
                    "high": sum(x["severity"] == "high" for x in changes),
                    "medium": sum(x["severity"] == "medium" for x in changes),
                    "low": sum(x["severity"] == "low" for x in changes)},
        "changes": changes,
        "inventory_after": [after[port].to_dict() for port in sorted(after)],
    }


def threshold_hit(report: dict[str, Any], level: str) -> bool:
    if level == "none":
        return False
    return any(RANK[change["severity"]] >= RANK[level] for change in report["changes"])
