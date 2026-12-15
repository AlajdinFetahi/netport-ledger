"""Parse Cisco IOS / IOS-XE show interfaces status snapshots."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path

HEADER = ("port", "name", "status", "vlan", "duplex", "speed", "type")


class ParseError(ValueError):
    """Unsupported or invalid switch status snapshot."""


@dataclass(frozen=True)
class SwitchPort:
    port: str
    name: str
    status: str
    vlan: str
    duplex: str
    speed: str
    media_type: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


def _header_positions(line: str) -> list[int] | None:
    lower = line.lower()
    positions = [lower.find(word) for word in HEADER]
    if any(index < 0 for index in positions):
        return None
    if positions != sorted(positions) or len(set(positions)) != len(positions):
        return None
    if not re.match(r"^\s*Port\s+Name\s+Status\s+Vlan\s+Duplex\s+Speed\s+Type\s*$", line, re.I):
        return None
    return positions


def parse_interfaces_status(text: str) -> dict[str, SwitchPort]:
    """Parse one IOS fixed-width table, retaining names containing spaces."""
    rows: dict[str, SwitchPort] = {}
    positions: list[int] | None = None
    for raw in text.splitlines():
        line = raw.rstrip("\r\n")
        if positions is None:
            positions = _header_positions(line)
            continue
        if not line.strip():
            continue
        if _header_positions(line) is not None:
            raise ParseError("Snapshot contains more than one status table")
        fields = [line[positions[i]:positions[i + 1]].strip()
                  for i in range(len(positions) - 1)]
        fields.append(line[positions[-1]:].strip())
        port, name, status, vlan, duplex, speed, media_type = fields
        if not (re.fullmatch(r"[A-Za-z][A-Za-z0-9./:_-]*\d", port) and status and vlan):
            continue
        if port in rows:
            raise ParseError(f"Duplicate port in snapshot: {port}")
        rows[port] = SwitchPort(port, name, status, vlan, duplex, speed, media_type)
    if positions is None:
        raise ParseError("Could not find a Cisco 'show interfaces status' header")
    if not rows:
        raise ParseError("No switchports could be parsed. Check for an IOS status table")
    return rows


def parse_file(path: Path) -> dict[str, SwitchPort]:
    try:
        content = path.read_text(encoding="utf-8-sig")
    except UnicodeError as exc:
        raise ParseError(f"File must be UTF-8 encoded: {path}") from exc
    return parse_interfaces_status(content)
