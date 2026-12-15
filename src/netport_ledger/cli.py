"""Offline switchport auditing and inventory, without access to network devices."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .audit import build_inventory, build_report, threshold_hit
from .output import OutputError, validate_outputs, write_report
from .parser import ParseError, read_snapshot
from .render import html_report, inventory_csv


def _print_line(message: str, *, stream=None) -> None:
    stream = sys.stdout if stream is None else stream
    encoding = getattr(stream, "encoding", None)
    if encoding:
        message = message.encode(encoding, errors="backslashreplace").decode(encoding)
    print(message, file=stream)


def _add_common_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", type=Path, help="Write a machine-readable JSON report")
    parser.add_argument("--redact-descriptions", action="store_true",
                        help="Hide interface descriptions in console and reports (not full anonymization)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="netport-ledger", description="Offline switchport inventory and change auditing")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    comp = sub.add_parser("compare", help="Compare two Cisco IOS/IOS-XE status captures")
    comp.add_argument("before", type=Path, help="Previous UTF-8 status capture")
    comp.add_argument("after", type=Path, help="Current UTF-8 status capture")
    comp.add_argument("--html", type=Path, help="Write a standalone HTML change report")
    comp.add_argument("--fail-on", choices=("none", "low", "medium", "high"), default="none",
                      help="Exit 1 for changes at or above this severity (default: none)")
    _add_common_options(comp)
    inventory = sub.add_parser("inventory", help="Export the ports from one status capture")
    inventory.add_argument("capture", type=Path, help="UTF-8 status capture")
    inventory.add_argument("--csv", type=Path, help="Write spreadsheet-safe CSV inventory")
    _add_common_options(inventory)
    args = parser.parse_args(argv)
    try:
        inputs = [args.before, args.after] if args.command == "compare" else [args.capture]
        formats = ("html", "json") if args.command == "compare" else ("csv", "json")
        destinations = [(format_, getattr(args, format_)) for format_ in formats
                        if getattr(args, format_) is not None]
        validate_outputs(inputs, [path for _, path in destinations])
        if args.command == "compare":
            report = build_report(read_snapshot(args.before), read_snapshot(args.after),
                                  redact_descriptions=args.redact_descriptions)
        else:
            report = build_inventory(read_snapshot(args.capture),
                                     redact_descriptions=args.redact_descriptions)

        # Render everything before writing any destination.
        rendered = []
        for format_, path in destinations:
            if format_ == "html":
                content = html_report(report)
            elif format_ == "csv":
                content = inventory_csv(report)
            else:
                content = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
            rendered.append((path, content))
        for path, content in rendered:
            write_report(path, content)
            _print_line(f"Saved: {path}")

        summary = report["summary"]
        if args.command == "inventory":
            _print_line(f"Ports: {summary['ports']}")
            for port in report["inventory"]:
                _print_line(f"  {port['port']}: {port['status']} | VLAN {port['vlan']} | {port['name']}")
            return 0

        _print_line(f"Ports: {summary['ports_before']} -> {summary['ports_after']} | "
              f"changed ports: {summary['changed_ports']} | changes: {summary['changes']} "
              f"(high={summary['high']}, medium={summary['medium']}, low={summary['low']})")
        for change in report["changes"]:
            _print_line(f"  [{change['severity'].upper()}] {change['port']}: {change['field']}: "
                  f"{change['before']!r} -> {change['after']!r}")
        return 1 if threshold_hit(report, args.fail_on) else 0
    except (ParseError, OutputError, OSError) as exc:
        _print_line(f"Error: {exc}", stream=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
