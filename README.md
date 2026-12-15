# NetPort Ledger

[![Python CI](https://github.com/AlajdinFetahi/netport-ledger/actions/workflows/ci.yml/badge.svg)](https://github.com/AlajdinFetahi/netport-ledger/actions/workflows/ci.yml)

**Offline switchport inventory and change reports for network engineers.**

Turn saved Cisco IOS / IOS-XE `show interfaces status` tables into a port inventory, or compare two captures before and after a maintenance window. NetPort Ledger reads local files and writes local reports. It does not connect to switches, request credentials, or change device configurations.

## What it does

- Compares port presence, description, status, VLAN, duplex, speed, and media type.
- Produces a standalone HTML change report and structured JSON.
- Exports a single capture as a CSV or JSON inventory.
- Records the SHA-256 digest of the exact bytes used for each parsed capture.
- Can hide interface descriptions in console output and exported reports.
- Rejects malformed rows and unsupported layouts instead of silently skipping ports.
- Supports severity thresholds for scripts and CI.

Python **3.11+** is required. The application has no third-party runtime dependencies. Installing the package may download Python build tools; running an analysis needs no network connection.

## Quick start

### Windows PowerShell

```powershell
git clone https://github.com/AlajdinFetahi/netport-ledger.git
cd netport-ledger
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install .
.venv\Scripts\netport-ledger.exe --version
.venv\Scripts\netport-ledger.exe compare examples/before.txt examples/after.txt --html reports/demo.html --json reports/demo.json
Start-Process reports/demo.html
```

### Linux or macOS

```bash
git clone https://github.com/AlajdinFetahi/netport-ledger.git
cd netport-ledger
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/netport-ledger --version
.venv/bin/netport-ledger compare examples/before.txt examples/after.txt --html reports/demo.html --json reports/demo.json
```

Open `reports/demo.html` in your browser. The example captures contain synthetic data.

The demo compares four ports and identifies these three changes:

| Port | Field | Before | After |
| --- | --- | --- | --- |
| `Gi1/0/2` | VLAN | `20` | `200` |
| `Gi1/0/3` | Status | `notconnect` | `connected` |
| `Gi1/0/4` | Status | `connected` | `err-disabled` |

## Common commands

These examples assume the environment containing the installed command is active. You can also use the executable paths from the quick start.

```bash
# Export one capture as an inventory.
netport-ledger inventory examples/after.txt --csv reports/ports.csv --json reports/inventory.json

# Hide interface descriptions in every output from this comparison.
netport-ledger compare examples/before.txt examples/after.txt --redact-descriptions --html reports/redacted.html --json reports/redacted.json

# Return exit status 1 if a high-severity change is found.
netport-ledger compare examples/before.txt examples/after.txt --fail-on high
```

`--redact-descriptions` removes interface descriptions only. Port identifiers, VLANs, file names, digests, and other network fields remain visible. It is **not full anonymization**.

Exit codes: **0** for a completed analysis below the selected threshold; **1** when a comparison reaches the threshold; **2** for invalid input, arguments, or an I/O error. The default threshold is `none`, so detected changes do not change a successful exit status.

See the [usage guide](docs/USAGE.md) for input requirements, severity rules, export behavior, and troubleshooting.

## Supported scope

This first release targets the fixed-width Cisco IOS / IOS-XE table layout with the columns `Port Name Status Vlan Duplex Speed Type`. Coverage is based on synthetic fixtures. Compatibility with every device or firmware variant has not been established through device testing.

SSH collection, configuration writes, auto-remediation, multi-switch files, and parsers for NX-OS, IOS XR, Juniper, or MikroTik are outside this release. Capture files must contain a complete supported table, without terminal pagination or wrapped rows.

A severity label is a review aid. A status change alone does not prove an outage, and a file digest does not verify a device's identity or the authenticity of a capture.

## Development and contributions

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

The CI configuration targets Python 3.11–3.14 on Ubuntu and Windows. The badge above links to the actual run results. macOS is not part of that matrix.

Useful contributions include synthetic fixtures for documented table variants, reproducible parser bugs, clearer documentation, and focused tests. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request and [SECURITY.md](SECURITY.md) before sharing capture data.

Planned directions are additional vendor parsers, approved-change rules, and improved handling of documented output variants. These are plans, not current features.

## Maintainer and license

Maintained by [Alajdin Fetahi](https://github.com/AlajdinFetahi). This is a new project with an initial release and a limited validation scope; community feedback is welcome.

Licensed under [Apache-2.0](LICENSE). See the [changelog](CHANGELOG.md) and [release notes](docs/releases/v0.1.0.md). NetPort Ledger is an independent project and is not affiliated with Cisco.
