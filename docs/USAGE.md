# Usage guide

## Installation

NetPort Ledger requires Python 3.11 or newer. Clone the source into a directory you control and install it in a virtual environment. No switch access or credentials are needed to run the examples.

### Windows PowerShell

```powershell
git clone https://github.com/AlajdinFetahi/netport-ledger.git
cd netport-ledger
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install .
.venv\Scripts\netport-ledger.exe --version
```

Use `.venv\Scripts\netport-ledger.exe` in place of `netport-ledger` in the remaining examples. Directly invoking the executable avoids changing PowerShell's script execution policy.

### Linux and macOS

```bash
git clone https://github.com/AlajdinFetahi/netport-ledger.git
cd netport-ledger
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/netport-ledger --version
```

Use `.venv/bin/netport-ledger` in place of `netport-ledger` below, or activate the virtual environment first. Package installation may fetch build tools from a Python package index. Once installed, capture analysis is offline. Ubuntu and Windows are covered by the configured CI matrix; macOS is not.

The module entry point also works with the environment's Python:

```bash
python -m netport_ledger --help
```

For development, install with `python -m pip install -e .` so source edits are reflected without reinstalling.

## Preparing a capture

On a switch you administer, collect the plain-text output of:

```text
show interfaces status
```

The supported format is a fixed-width table with this column order:

```text
Port      Name               Status       Vlan       Duplex  Speed  Type
```

Keep the original column spacing; descriptions can contain spaces. Save a complete table as UTF-8 text. Collect without pagination, terminal color codes, or wrapped rows. A screenshot, CSV export, running configuration, or `show interfaces` detail output is not the same input format.

The parser requires nonempty status, VLAN, duplex, speed, and type columns. Tabs, repeated headers, pagination markers, and terminal control sequences are rejected. An empty description is allowed. It cannot detect a capture that ends cleanly between complete rows, so checking that all ports were captured remains necessary.

Use one switch table per file. Before comparing files, check that both captures describe the same switch and intended point in time. The CLI cannot establish device identity from these files. Input paths may be identical for a no-change check, but an output path must never refer to an input file.

The included `examples/before.txt` and `examples/after.txt` files are synthetic. They are useful for learning the commands and do not certify compatibility with a particular Cisco device or firmware release.

## Compare two captures

```bash
netport-ledger compare examples/before.txt examples/after.txt --html reports/demo.html --json reports/demo.json
```

The CLI prints a change summary and the detected field changes. `--html` writes a report you can open without an internet connection. `--json` writes the structured comparison for scripts. You may request either report, both reports, or console output only.

The comparison considers:

| Field | Meaning |
| --- | --- |
| Port presence | A port appears or disappears between captures. |
| `name` | The displayed interface description changes. |
| `status` | The reported operational state changes. |
| `vlan` | The displayed VLAN, trunk, or routed-port field changes. |
| `duplex` / `speed` | The reported negotiation or speed field changes. |
| `media_type` | The reported interface media type changes. |

Values describe the supplied status table; they do not independently verify the switch configuration. A removed row can be a real device change or a capture problem that still happens to look syntactically valid. Review the source and context.

### Severity and exit status

```bash
netport-ledger compare previous.txt current.txt --fail-on high
```

Severity rules are intentionally simple:

| Change | Severity |
| --- | --- |
| VLAN field changes | High |
| New status is `err-disabled`, `disabled`, `inactive`, `suspended`, or `suspnd` (case-insensitive) | High |
| Other status changes | Medium |
| Added or removed ports | Medium |
| Speed or duplex changes | Medium |
| Description or media type changes | Low |

`--fail-on low` matches low, medium, and high changes. `medium` matches medium and high. `high` matches only high. The default, `none`, does not treat changes as a command failure.

| Exit status | Meaning |
| --- | --- |
| `0` | Analysis completed; no selected threshold was reached. |
| `1` | Comparison completed and a change reached `--fail-on`. |
| `2` | Invalid arguments, unsupported/invalid input, or an I/O error. |

For the bundled before/after comparison, `--fail-on high` should return `1` because the demo includes a VLAN change and an `err-disabled` state. This is the requested policy result, not a parser failure.

The labels are review priorities. For example, `notconnect` becoming `connected` is medium under these rules even though it may be an expected improvement. Confirm alerts against your maintenance window.

## Export a port inventory

```bash
netport-ledger inventory examples/after.txt --csv reports/ports.csv --json reports/inventory.json
```

Inventory needs only one capture. It exports the parsed port fields rather than comparing them with a previous file. Choose CSV for spreadsheet use and JSON for automation. You may request both at once.

CSV values that resemble spreadsheet formulas are prefixed with an apostrophe. This deliberately changes the affected cell text so common spreadsheet applications treat it as data. Use JSON when you need the original parsed field value. JSON values still require appropriate validation and escaping in any application that consumes them.

## Hide interface descriptions

```bash
netport-ledger compare examples/before.txt examples/after.txt --redact-descriptions --html reports/change-redacted.html --json reports/change-redacted.json
netport-ledger inventory examples/after.txt --redact-descriptions --csv reports/ports-redacted.csv --json reports/ports-redacted.json
```

This option removes the text of interface descriptions from console output and the requested reports. It leaves the source capture untouched. It is useful when descriptions contain names, room numbers, service labels, or customer details.

**The option is not full anonymization.** Filenames, interface identifiers, VLANs, status, speed, media types, and input digests are still present. A private hostname or person's name embedded in a filename is not removed. Review every export before sharing it.

## Source hashes and report files

Each source SHA-256 value is calculated from the same bytes used for parsing, including their original encoding marker and line endings. Two visually identical text files with different byte encodings or line endings can therefore have different digests.

A hash helps identify which file was analyzed. It cannot prove which device generated the file, when the capture happened, or whether someone fabricated the input. A report generation timestamp describes report creation, not capture time.

The CLI rejects outputs that resolve to an input file or to the same destination as another output. Existing output files at valid, separate destinations can be replaced; choose filenames carefully.

Each report is written to a temporary file and then atomically replaced at its destination. If you request HTML and JSON together, the operation is not atomic across both files: one export can succeed before another encounters an I/O error. Check the exit status and reported saved paths. Filesystem protection assumes no other process is maliciously replacing paths during the command.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Command not found | Invoke the virtual environment's executable directly, as shown in installation. |
| Python version error | Install Python 3.11+ and recreate the virtual environment with that interpreter. |
| Header or table rejected | Confirm the command, column order, fixed spacing, and complete table. Unsupported vendor layouts are not silently accepted. |
| A row is rejected | Re-export plain text without wrapping, pagination markers, terminal controls, or truncated columns. Do not simply delete the affected row. |
| File encoding error | Save the complete capture as UTF-8 plain text. |
| Output-path error | Use separate report filenames that do not alias inputs or another output, including through links. |
| Exit status `1` | Check `--fail-on`; this can be an expected result for detected changes. |
| No changes detected | Check that you supplied the intended pair of captures from the same device and window. |

For an unresolved parser problem, open a [bug report](https://github.com/AlajdinFetahi/netport-ledger/issues) with a minimal synthetic capture and the command you ran. Follow the [security policy](../SECURITY.md) for sensitive reports.
