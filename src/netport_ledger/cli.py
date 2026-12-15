"""CLI for NetPort Ledger; all actions are offline and read-only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .audit import build_report, threshold_hit
from .parser import ParseError, parse_file
from .render import html_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="netport-ledger", description="Offline network switchport change auditor")
    sub = parser.add_subparsers(dest="command", required=True)
    comp = sub.add_parser("compare", help="Compare Cisco IOS/IOS-XE show interfaces status captures")
    comp.add_argument("before", type=Path, help="Previous snapshot (.txt)")
    comp.add_argument("after", type=Path, help="Current snapshot (.txt)")
    comp.add_argument("--html", type=Path, help="Write self-contained HTML report")
    comp.add_argument("--json", type=Path, help="Write machine-readable JSON report")
    comp.add_argument("--fail-on", choices=("none", "low", "medium", "high"), default="none",
                      help="Exit 1 when changes reach this severity (default: none)")
    args = parser.parse_args(argv)
    try:
        before = parse_file(args.before)
        after = parse_file(args.after)
        report = build_report(before, after, args.before, args.after)
        for path, content in ((args.html, html_report(report) if args.html else ""),
                              (args.json, json.dumps(report, indent=2, ensure_ascii=False) + "\n" if args.json else "")):
            if path is not None:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
                print(f"Saved: {path}")
        s = report["summary"]
        print(f"Ports: {s['ports_before']} → {s['ports_after']} | changed ports: {s['changed_ports']} | "
              f"changes: {s['changes']} (high={s['high']}, medium={s['medium']}, low={s['low']})")
        for change in report["changes"]:
            print(f"  [{change['severity'].upper()}] {change['port']}: {change['field']}: "
                  f"{change['before']!r} → {change['after']!r}")
        return 1 if threshold_hit(report, args.fail_on) else 0
    except (ParseError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
