# Contributing to NetPort Ledger

Thank you for helping improve a small, practical tool for network engineers. Useful contributions include reproducible bug reports, synthetic capture fixtures, tests, and documentation. Discuss substantial parser or feature changes in an [issue](https://github.com/AlajdinFetahi/netport-ledger/issues) before implementing them.

## Local development

Clone the repository and create a Python 3.11+ virtual environment as described in the [README](README.md). Install an editable copy inside that environment:

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
python -m netport_ledger compare examples/before.txt examples/after.txt --html reports/demo.html --json reports/demo.json
python -m netport_ledger inventory examples/after.txt --csv reports/ports.csv --json reports/inventory.json
```

The last two commands create local demonstration outputs. Generated reports are ignored by Git.

## Reporting a bug

Explain the command you ran, the expected result, the actual result, and your Python/operating-system versions. For a parser issue, include a **synthetic** input that preserves the layout responsible for the problem. If known, identify the device family and software version whose format you are reproducing. Clearly distinguish a synthetic example from a capture verified on hardware.

Never post production captures, credentials, or private infrastructure data. Interface descriptions can identify people, locations, equipment, or services even when a capture contains no IP addresses. See [SECURITY.md](SECURITY.md) for reporting a sensitive issue privately.

## Preparing a pull request

Keep changes focused and explain the practical problem they solve. For a behavior change, add or update a test that demonstrates the expected result. Use independently specified assertions where possible: a test that merely reproduces the same parsing logic can miss the same defect.

Parser changes should cover both valid input and malformed input near the affected format. A partial capture must not quietly turn into a seemingly complete inventory. Changes to report output should preserve HTML escaping, CSV spreadsheet protection, description redaction, and source-file protection.

Run the test suite and the relevant commands locally. Report what you actually tested; do not imply that untested devices or platforms are supported. Automated CI results are available in the pull request.

## Scope and design

The default tool processes local captures. Device configuration writes, credential collection, and automatic remediation are outside its scope. Keep runtime dependencies optional only when there is a clear reason; the current CLI uses the Python standard library.

Avoid introducing remote fonts, scripts, or assets into HTML reports. Keep JSON suitable for automation, CSV suitable for a spreadsheet, and operational severity rules documented rather than implicit.

By submitting a contribution, you agree to license it under the repository's [Apache-2.0 license](LICENSE). Preserve attribution and license notices for any third-party material you introduce.
