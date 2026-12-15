"""Parse one complete Cisco IOS / IOS-XE switchport status table."""
from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from types import MappingProxyType

HEADER = ("port", "name", "status", "vlan", "duplex", "speed", "type")
_HEADER_PATTERN = re.compile(
    r"^ *Port +Name +Status +Vlan +Duplex +Speed +Type *$", re.IGNORECASE
)
_PORT_PATTERN = re.compile(r"[A-Za-z][A-Za-z-]*\d+(?:/\d+)*(?::\d+)?(?:\.\d+)?")
_STATUS_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
_SPEED_PATTERN = re.compile(
    r"(?:a-)?(?:\d+(?:\.\d+)?[KMGT]?|auto|unknown|unavail)|--", re.IGNORECASE
)
_DUPLEX_VALUES = frozenset({"auto", "full", "half", "a-full", "a-half", "unknown", "--"})
_PROMPT_PATTERN = re.compile(r"[A-Za-z0-9_.:/-]+(?:\([A-Za-z0-9_.:/-]+\))?[#>]")


class ParseError(ValueError):
    """Unsupported, incomplete, or ambiguous switch status snapshot."""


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


@dataclass(frozen=True)
class SwitchSnapshot:
    """Parsed ports and the digest of the exact bytes that produced them."""

    filename: str
    sha256: str
    ports: Mapping[str, SwitchPort]

    def __post_init__(self) -> None:
        # Copy before wrapping so that a caller cannot mutate our source mapping.
        object.__setattr__(self, "ports", MappingProxyType(dict(self.ports)))


def _header_positions(line: str) -> list[int] | None:
    if _HEADER_PATTERN.fullmatch(line) is None:
        return None
    lower = line.lower()
    return [lower.index(word) for word in HEADER]


def _checked_text(text: str) -> str:
    """Reject terminal formatting rather than guessing what it displayed."""
    text = text.removeprefix("\ufeff").replace("\r\n", "\n")
    if re.search(r"--\s*more\s*--", text, re.IGNORECASE):
        raise ParseError("Paginated capture: disable terminal pagination and capture the full table")
    if any((ord(char) < 32 and char != "\n") or 127 <= ord(char) <= 159 for char in text):
        raise ParseError("Control characters or tabs in capture; use unformatted fixed-width text")
    if any(char in text for char in ("\ufeff", "\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u2066", "\u2067", "\u2068", "\u2069")):
        raise ParseError("Unsupported hidden formatting characters in capture")
    return text


def _parse_row(line: str, positions: list[int], line_number: int) -> SwitchPort:
    fields = [line[positions[i]:positions[i + 1]].strip()
              for i in range(len(positions) - 1)]
    fields.append(line[positions[-1]:].strip())
    port, name, status, vlan, duplex, speed, media_type = fields
    prefix = f"Malformed or truncated status row at line {line_number}"
    if _PORT_PATTERN.fullmatch(port) is None or line[:positions[0]].strip():
        raise ParseError(f"{prefix}: invalid interface column")
    if _STATUS_PATTERN.fullmatch(status) is None:
        raise ParseError(f"{prefix}: invalid status column")
    valid_vlan = vlan.lower() in {"trunk", "routed", "unassigned"}
    if vlan.isascii() and vlan.isdecimal():
        valid_vlan = 1 <= int(vlan) <= 4094
    if not valid_vlan:
        raise ParseError(f"{prefix}: invalid VLAN column")
    if duplex.lower() not in _DUPLEX_VALUES or _SPEED_PATTERN.fullmatch(speed) is None:
        raise ParseError(f"{prefix}: invalid duplex or speed column")
    if not media_type:
        raise ParseError(f"{prefix}: missing interface type")
    return SwitchPort(port, name, status, vlan, duplex, speed, media_type)


def parse_interfaces_status(text: str) -> dict[str, SwitchPort]:
    """Parse one fixed-width table, preserving names containing spaces.

    Arbitrary preamble is permitted before the header. After the header, every
    nonempty line must be a valid row or a closing terminal prompt. Unsupported
    rows are rejected instead of being silently interpreted as removed ports.
    This cannot detect a capture that ends exactly between two complete rows.
    """
    rows: dict[str, SwitchPort] = {}
    positions: list[int] | None = None
    table_closed = False
    for line_number, line in enumerate(_checked_text(text).split("\n"), start=1):
        header_positions = _header_positions(line)
        if positions is None:
            positions = header_positions
            continue
        if not line.strip():
            continue
        if header_positions is not None:
            raise ParseError("Snapshot contains more than one status table or a repeated header")
        if table_closed:
            raise ParseError(f"Unexpected content after closing prompt at line {line_number}")
        if _PROMPT_PATTERN.fullmatch(line.strip()) is not None:
            table_closed = True
            continue
        row = _parse_row(line, positions, line_number)
        if row.port in rows:
            raise ParseError(f"Duplicate port in snapshot: {row.port}")
        rows[row.port] = row
    if positions is None:
        raise ParseError("Could not find a Cisco 'show interfaces status' header")
    if not rows:
        raise ParseError("No switchports could be parsed. Check for a complete IOS status table")
    return rows


def read_snapshot(path: Path) -> SwitchSnapshot:
    """Read once so the fingerprint and parsed ports describe identical bytes."""
    raw = path.read_bytes()
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ParseError(f"File must be UTF-8 encoded: {path}") from exc
    ports = parse_interfaces_status(content)
    return SwitchSnapshot(path.name, hashlib.sha256(raw).hexdigest(), ports)


def parse_file(path: Path) -> dict[str, SwitchPort]:
    """Compatibility helper for callers that only need the port dictionary."""
    return dict(read_snapshot(path).ports)
