import json
import tempfile
import unittest
from pathlib import Path

from netport_ledger.audit import build_report, threshold_hit
from netport_ledger.cli import main
from netport_ledger.parser import ParseError, parse_interfaces_status, parse_file, read_snapshot
from netport_ledger.render import html_report

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class ParsingTests(unittest.TestCase):
    def test_descriptions_with_spaces(self):
        ports = parse_file(EXAMPLES / "before.txt")
        self.assertEqual(len(ports), 4)
        self.assertEqual(ports["Gi1/0/2"].name, "Accounting PC")
        self.assertEqual(ports["Gi1/0/1"].vlan, "trunk")

    def test_invalid_format_rejected(self):
        with self.assertRaises(ParseError):
            parse_interfaces_status("random text with no table")

    def test_duplicate_port_rejected(self):
        data = (EXAMPLES / "before.txt").read_text()
        with self.assertRaises(ParseError):
            parse_interfaces_status(data + data.splitlines()[2] + "\n")

    def test_empty_table_rejected(self):
        with self.assertRaises(ParseError):
            parse_interfaces_status("Port Name Status Vlan Duplex Speed Type\n")


class AuditTests(unittest.TestCase):
    def setUp(self):
        a, b = EXAMPLES / "before.txt", EXAMPLES / "after.txt"
        self.report = build_report(read_snapshot(a), read_snapshot(b))

    def test_detects_demo_vlan_and_status_changes(self):
        changes = {(c["port"], c["field"]) for c in self.report["changes"]}
        self.assertIn(("Gi1/0/2", "vlan"), changes)
        self.assertIn(("Gi1/0/3", "status"), changes)
        self.assertIn(("Gi1/0/4", "status"), changes)
        self.assertEqual(self.report["summary"]["changed_ports"], 3)
        self.assertEqual(self.report["summary"]["changes"], 3)
        self.assertEqual(self.report["summary"]["high"], 2)

    def test_threshold(self):
        self.assertTrue(threshold_hit(self.report, "high"))
        self.assertFalse(threshold_hit(self.report, "none"))

    def test_clean_comparison(self):
        a = EXAMPLES / "before.txt"
        snapshot = read_snapshot(a)
        self.assertEqual(build_report(snapshot, snapshot)["summary"]["changes"], 0)

    def test_report_escapes_user_input(self):
        a = EXAMPLES / "before.txt"
        snapshot = read_snapshot(a)
        raw = a.read_text(encoding="utf-8").replace("Accounting PC", "<script>".ljust(13))
        with tempfile.TemporaryDirectory() as d:
            changed = Path(d) / "changed.txt"
            changed.write_text(raw, encoding="utf-8")
            report = build_report(snapshot, read_snapshot(changed))
            html = html_report(report)
            self.assertNotIn("<script>", html)
            self.assertIn("&lt;script&gt;", html)

    def test_json_output_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "report.json"
            code = main(["compare", str(EXAMPLES / "before.txt"), str(EXAMPLES / "after.txt"),
                         "--json", str(out), "--fail-on", "high"])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out.read_text())["schema_version"], "1.0")
            self.assertEqual(main(["compare", str(EXAMPLES / "before.txt"), str(EXAMPLES / "before.txt"),
                                   "--fail-on", "high"]), 0)


if __name__ == "__main__":
    unittest.main()
