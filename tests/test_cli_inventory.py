import csv
import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from netport_ledger.audit import build_inventory, build_report
from netport_ledger.cli import main
from netport_ledger.output import write_report
from netport_ledger.parser import read_snapshot
from netport_ledger.render import html_report, inventory_csv

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class CliSafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.before = self.root / "before.txt"
        self.after = self.root / "after.txt"
        self.before.write_bytes((EXAMPLES / "before.txt").read_bytes())
        self.after.write_bytes((EXAMPLES / "after.txt").read_bytes())

    def run_cli(self, args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main([str(arg) for arg in args])
        return code, stdout.getvalue(), stderr.getvalue()

    def test_compare_rejects_both_input_destinations_without_writes(self):
        original = (self.before.read_bytes(), self.after.read_bytes())
        for source in (self.before, self.after):
            for option in ("--json", "--html"):
                with self.subTest(source=source.name, option=option):
                    result = self.run_cli(["compare", self.before, self.after, option, source])
                    self.assertEqual(result[0], 2)
                    self.assertIn("aliases an input", result[2])
                    self.assertEqual((self.before.read_bytes(), self.after.read_bytes()), original)

    def test_inventory_rejects_input_destination(self):
        original = self.after.read_bytes()
        code, _, _ = self.run_cli(["inventory", self.after, "--csv", self.after])
        self.assertEqual(code, 2)
        self.assertEqual(self.after.read_bytes(), original)

    def test_equal_output_paths_rejected_before_any_report_is_created(self):
        out = self.root / "new" / "report"
        code, _, error = self.run_cli(["compare", self.before, self.after, "--html", out, "--json", out])
        self.assertEqual(code, 2)
        self.assertIn("different destination", error)
        self.assertFalse(out.parent.exists())

    def test_relative_alias_rejected(self):
        alias = self.root / "." / "before.txt"
        code, _, _ = self.run_cli(["compare", self.before, self.after, "--html", alias])
        self.assertEqual(code, 2)

    def test_hardlink_input_alias_rejected(self):
        alias = self.root / "alias.json"
        try:
            os.link(self.before, alias)
        except OSError as exc:
            self.skipTest(f"Hardlinks unavailable: {exc}")
        original = self.before.read_bytes()
        code, _, _ = self.run_cli(["compare", self.before, self.after, "--json", alias])
        self.assertEqual(code, 2)
        self.assertEqual(self.before.read_bytes(), original)

    def test_symlink_input_alias_rejected(self):
        alias = self.root / "alias.html"
        try:
            alias.symlink_to(self.after)
        except OSError as exc:
            self.skipTest(f"Symlinks unavailable: {exc}")
        original = self.after.read_bytes()
        code, _, _ = self.run_cli(["compare", self.before, self.after, "--html", alias])
        self.assertEqual(code, 2)
        self.assertEqual(self.after.read_bytes(), original)

    def test_cyclic_output_symlink_returns_error_without_traceback(self):
        cycle = self.root / "cycle.json"
        try:
            cycle.symlink_to(cycle.name)
        except OSError as exc:
            self.skipTest(f"Symlinks unavailable: {exc}")
        code, _, error = self.run_cli(["inventory", self.after, "--json", cycle])
        self.assertEqual(code, 2)
        self.assertIn("Error:", error)

    def test_non_ascii_capture_on_ascii_console_retains_utf8_export(self):
        self.after.write_text(self.after.read_text(encoding="utf-8").replace("Accounting PC", "Zyrë Person".ljust(13)),
                              encoding="utf-8")
        out = self.root / "inventory.json"
        buffer = io.BytesIO()
        console = io.TextIOWrapper(buffer, encoding="ascii", write_through=True)
        with redirect_stdout(console):
            code = main(["inventory", str(self.after), "--json", str(out)])
        self.assertEqual(code, 0)
        self.assertIn("Zyr\\xeb Person", buffer.getvalue().decode("ascii"))
        self.assertIn("Zyrë Person", out.read_text(encoding="utf-8"))
        console.detach()

    def test_malformed_capture_does_not_overwrite_existing_report(self):
        out = self.root / "report.json"
        out.write_text("existing report", encoding="utf-8")
        self.after.write_text("not a status table", encoding="utf-8")
        code, _, _ = self.run_cli(["compare", self.before, self.after, "--json", out])
        self.assertEqual(code, 2)
        self.assertEqual(out.read_text(encoding="utf-8"), "existing report")

    def test_failed_atomic_replace_preserves_old_report_and_cleans_stage(self):
        out = self.root / "report.json"
        out.write_text("old", encoding="utf-8")
        with patch("netport_ledger.output.os.replace", side_effect=OSError("blocked")):
            with self.assertRaises(OSError):
                write_report(out, "new")
        self.assertEqual(out.read_text(encoding="utf-8"), "old")
        self.assertEqual(list(self.root.glob(".report.json.*.tmp")), [])

    def test_inventory_exports_and_console_match_capture(self):
        json_path, csv_path = self.root / "ports.json", self.root / "ports.csv"
        code, console, _ = self.run_cli(["inventory", self.after, "--json", json_path, "--csv", csv_path])
        self.assertEqual(code, 0)
        report = json.loads(json_path.read_text(encoding="utf-8"))
        rows = list(csv.DictReader(io.StringIO(csv_path.read_text(encoding="utf-8"))))
        self.assertEqual(report["summary"]["ports"], 4)
        self.assertEqual(report["source"]["sha256"], hashlib.sha256(self.after.read_bytes()).hexdigest())
        self.assertEqual(rows[1]["vlan"], "200")
        self.assertEqual(rows[3]["status"], "err-disabled")
        self.assertIn("Ports: 4", console)

    def test_redaction_applies_to_inventory_console_json_and_csv(self):
        json_path, csv_path = self.root / "ports.json", self.root / "ports.csv"
        code, console, _ = self.run_cli(["inventory", self.after, "--redact-descriptions",
                                       "--json", json_path, "--csv", csv_path])
        self.assertEqual(code, 0)
        for output in (console, json_path.read_text(encoding="utf-8"), csv_path.read_text(encoding="utf-8")):
            self.assertNotIn("Accounting PC", output)
            self.assertNotIn("Core Uplink", output)
            self.assertIn("[redacted]", output)

    def test_redaction_applies_to_comparison_console_html_and_json(self):
        self.after.write_text(self.after.read_text(encoding="utf-8").replace("Accounting PC", "Secret Person"),
                              encoding="utf-8")
        json_path, html_path = self.root / "diff.json", self.root / "diff.html"
        code, console, _ = self.run_cli(["compare", self.before, self.after, "--redact-descriptions",
                                       "--json", json_path, "--html", html_path])
        self.assertEqual(code, 0)
        for output in (console, json_path.read_text(encoding="utf-8"), html_path.read_text(encoding="utf-8")):
            self.assertNotIn("Accounting PC", output)
            self.assertNotIn("Secret Person", output)
            self.assertIn("[redacted]", output)


class EvidenceAndExportTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = read_snapshot(EXAMPLES / "before.txt")

    def test_source_digest_and_results_do_not_change_when_file_is_modified(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "capture.txt"
            original = (EXAMPLES / "before.txt").read_bytes()
            path.write_bytes(original)
            before = read_snapshot(path)
            path.write_bytes(b"file changed after it was read")
            report = build_report(before, self.snapshot)
            self.assertEqual(report["source"]["before"]["sha256"], hashlib.sha256(original).hexdigest())
            self.assertEqual(report["summary"]["changes"], 0)

    def test_natural_port_sorting_in_inventory_and_changes(self):
        port = self.snapshot.ports["Gi1/0/1"]
        ports = {name: replace(port, port=name) for name in ("Gi1/0/10", "Gi1/0/2", "Gi1/0/1")}
        before = replace(self.snapshot, ports=ports)
        after = replace(before, ports={name: replace(item, vlan="99") for name, item in ports.items()})
        expected = ["Gi1/0/1", "Gi1/0/2", "Gi1/0/10"]
        self.assertEqual([row["port"] for row in build_inventory(before)["inventory"]], expected)
        self.assertEqual([row["port"] for row in build_report(before, after)["changes"]], expected)

    def test_csv_quotes_commas_and_defuses_formula_prefixes(self):
        port = self.snapshot.ports["Gi1/0/1"]
        for name in ('=1+1', '+1', '-1', '@SUM(A1)', ' =1', 'Desk, "A"', 'Zyrë'):
            with self.subTest(name=name):
                snapshot = replace(self.snapshot, ports={port.port: replace(port, name=name)})
                report = build_inventory(snapshot)
                rows = list(csv.DictReader(io.StringIO(inventory_csv(report))))
                expected = "'" + name if name.lstrip().startswith(("=", "+", "-", "@")) else name
                self.assertEqual(rows[0]["name"], expected)
                self.assertEqual(report["inventory"][0]["name"], name)

    def test_added_removed_ports_and_speed_duplex_changes(self):
        ports = dict(self.snapshot.ports)
        removed = ports.pop("Gi1/0/4")
        ports["Gi1/0/5"] = replace(removed, port="Gi1/0/5")
        ports["Gi1/0/2"] = replace(ports["Gi1/0/2"], speed="a-1000", duplex="a-half")
        report = build_report(self.snapshot, replace(self.snapshot, ports=ports))
        found = {(row["port"], row["field"], row["kind"]) for row in report["changes"]}
        self.assertEqual(found, {("Gi1/0/4", "presence", "removed"), ("Gi1/0/5", "presence", "added"),
                                 ("Gi1/0/2", "speed", "changed"), ("Gi1/0/2", "duplex", "changed")})

    def test_html_escapes_source_filenames_and_all_descriptions(self):
        port = self.snapshot.ports["Gi1/0/1"]
        dangerous = '<img src=x onerror="alert(1)">'
        after = replace(self.snapshot, filename=dangerous, ports={port.port: replace(port, name=dangerous)})
        html = html_report(build_report(self.snapshot, after))
        self.assertNotIn("<img", html)
        self.assertIn("&lt;img", html)


if __name__ == "__main__":
    unittest.main()
