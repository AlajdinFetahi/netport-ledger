"""Regression cases for incomplete captures and source fingerprint integrity."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from netport_ledger.parser import ParseError, parse_file, parse_interfaces_status, read_snapshot


HEADER = "Port      Name               Status       Vlan       Duplex  Speed  Type"


def row(port="Gi1/0/1", name="Office PC", status="connected", vlan="20",
        duplex="a-full", speed="a-1000", media_type="10/100/1000BaseTX"):
    return (f"{port:<10}{name:<19}{status:<13}{vlan:<11}"
            f"{duplex:<8}{speed:<7}{media_type}")


def capture(*rows):
    return "Switch01#show interfaces status\n" + HEADER + "\n" + "\n".join(rows) + "\n"


class ParserEdgeTests(unittest.TestCase):
    def test_preserves_blank_and_spaced_descriptions(self):
        ports = parse_interfaces_status(capture(row(name=""), row(port="Gi1/0/2", name="Guest Desk West")))
        self.assertEqual(ports["Gi1/0/1"].name, "")
        self.assertEqual(ports["Gi1/0/2"].name, "Guest Desk West")

    def test_supported_interface_names_and_closing_prompt(self):
        names = ["Fa0/1", "Gi1/0/1", "Te2/1/1", "Po1"]
        ports = parse_interfaces_status(capture(*(row(port=p) for p in names)) + "Switch01#\n")
        self.assertEqual(list(ports), names)

    def test_truncated_row_is_not_valid_inventory(self):
        for length in (10, 29, 43, 54, 62, 68):
            with self.subTest(length=length), self.assertRaises(ParseError):
                parse_interfaces_status(capture(row(), row(port="Gi1/0/2")[:length]))

    def test_malformed_row_is_not_silently_removed(self):
        invalid_rows = [
            row(port="Bad!0/2"),
            row(port="Gi1/0/2", status="con nec ted"),
            row(port="Gi1/0/2", vlan="forty"),
            row(port="Gi1/0/2", vlan="4095"),
            row(port="Gi1/0/2", duplex="a-fu"),
            row(port="Gi1/0/2", speed="100wrong"),
            row(port="Gi1/0/2", name="A description too wide for this table"),
            "% Invalid input detected",
        ]
        for invalid in invalid_rows:
            with self.subTest(row=invalid), self.assertRaises(ParseError):
                parse_interfaces_status(capture(row(), invalid))

    def test_multiple_tables_and_content_after_prompt_fail(self):
        for suffix in (HEADER + "\n" + row(port="Gi1/0/2"),
                       "Switch01#\n" + row(port="Gi1/0/2"),
                       "Switch02#show interfaces status\n" + HEADER):
            with self.subTest(suffix=suffix), self.assertRaises(ParseError):
                parse_interfaces_status(capture(row()) + suffix)

    def test_terminal_controls_and_pagination_fail(self):
        for unsafe in ("--More--", "-- More --", "\x1b[31m", "\x08", "\x00", "\t", "\r", "\u202e"):
            with self.subTest(unsafe=repr(unsafe)), self.assertRaises(ParseError):
                parse_interfaces_status(capture(row()) + unsafe)

    def test_utf8_bom_crlf_and_trunk_routed_values(self):
        text = "\ufeff" + capture(row(vlan="trunk"), row(port="Po1", vlan="routed", speed="10G"))
        ports = parse_interfaces_status(text.replace("\n", "\r\n"))
        self.assertEqual(ports["Gi1/0/1"].vlan, "trunk")
        self.assertEqual(ports["Po1"].speed, "10G")


class SnapshotIntegrityTests(unittest.TestCase):
    def test_hash_is_bound_to_exact_parsed_bytes(self):
        raw = b"\xef\xbb\xbf" + capture(row()).replace("\n", "\r\n").encode("utf-8")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "switch.txt"
            path.write_bytes(raw)
            snapshot = read_snapshot(path)
            path.write_text("changed after snapshot", encoding="utf-8")
        self.assertEqual(snapshot.filename, "switch.txt")
        self.assertEqual(snapshot.sha256, hashlib.sha256(raw).hexdigest())
        self.assertEqual(snapshot.ports["Gi1/0/1"].vlan, "20")
        with self.assertRaises(TypeError):
            snapshot.ports["Gi1/0/2"] = snapshot.ports["Gi1/0/1"]

    def test_one_read_and_compatibility_dictionary(self):
        raw = capture(row()).encode("utf-8")
        with patch.object(Path, "read_bytes", return_value=raw) as read:
            result = parse_file(Path("switch.txt"))
        self.assertIsInstance(result, dict)
        self.assertEqual(result["Gi1/0/1"].name, "Office PC")
        read.assert_called_once_with()

    def test_invalid_utf8_reports_parse_error(self):
        with patch.object(Path, "read_bytes", return_value=b"\xff\xfeinvalid"):
            with self.assertRaisesRegex(ParseError, "UTF-8"):
                read_snapshot(Path("switch.txt"))


if __name__ == "__main__":
    unittest.main()
