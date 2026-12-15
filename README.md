# NetPort Ledger

**Offline switchport inventory and change auditing for network engineers.**

Compare two Cisco IOS / IOS-XE `show interfaces status` text captures and generate a reviewable report of VLAN, link-status, interface description, duplex, and speed changes.

- **Read-only and offline** — never connects to equipment or requests device credentials.
- **Evidence-aware** — input SHA-256 digests, per-field differences, and severity annotations.
- **Portable** — JSON and standalone HTML output.
- **CI-friendly** — configurable nonzero exit code for changes meeting a severity threshold.
- **Lightweight** — Python 3.11+, no third-party runtime dependencies.

## Quick start

```powershell
py -3 -m pip install -e .
netport-ledger compare examples/before.txt examples/after.txt --html reports/demo.html --json reports/demo.json
```

To run without installing, from the repository root:

```bash
PYTHONPATH=src python -m netport_ledger compare examples/before.txt examples/after.txt --html reports/demo.html --json reports/demo.json
```

Open `reports/demo.html` in a browser. Demo captures are fully synthetic.

### Change-detection CI

```bash
netport-ledger compare previous.txt current.txt --fail-on high
```

Exit codes: `0` = success/below threshold, `1` = change meets threshold, `2` = invalid input or I/O error.

## Capturing input

From a Cisco IOS / IOS-XE switch you are authorized to administer, capture the full output of:

```
show interfaces status
```

Save the output as UTF-8 plaintext; repeat after an approved change. **Never publish real captures or reports** without reviewing and sanitizing them: port descriptions can disclose sensitive infrastructure. This program never runs commands on devices.

## Scope

Supported in v0.1.0: fixed-width Cisco IOS / IOS-XE `show interfaces status` captures; descriptions with spaces; changed/added/removed ports; VLAN, status, description, duplex, speed, and media type; JSON/HTML reporting; and SHA-256 evidence digests.

Not supported: SSH device access, automated remediation, multiple-switch batch processing, or IOS XR / NX-OS / Juniper / MikroTik parsing.

Severity levels are operational heuristics, **not** verified outage detection. This is an independent community project and is not affiliated with Cisco.

## Development

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## Roadmap

1. Vendor-specific read-only parsers behind a common snapshot interface.
2. Approved-change rules and exception handling.
3. Additional synthetic device-format fixtures.
4. Optional redaction of sensitive descriptions.

## License and project maturity

Apache-2.0, see [LICENSE](LICENSE). This is an initial functional prototype, not an established or widely adopted open-source project. Community usage and sustained maintenance are future goals.
