# Changelog

## 0.1.0

First packaged release. Earlier repository commits contained an initial prototype with the same version number; there was no earlier tagged GitHub release.

### Features

- Offline comparison of two supported Cisco IOS / IOS-XE switchport status captures.
- Per-field change reports for added/removed ports, descriptions, link status, VLAN, duplex, speed, and media type.
- Standalone HTML and JSON comparison reports, with configurable severity-based exit status.
- Single-capture inventory export to CSV and JSON.
- Optional description redaction for console output and exports.
- A `--version` command and documented installation and usage examples.

### Reliability and security improvements since the prototype

- Hash the same immutable bytes used to parse each input instead of reading the path again for evidence.
- Reject malformed, truncated, paginated, or control-character-containing captures.
- Reject report destinations that alias an input or another output destination.
- Write each report through a temporary file with atomic replacement.
- Escape spreadsheet-formula-like CSV values while retaining ordinary JSON values.
- Expand regression coverage and the CI configuration to Python 3.11–3.14 on Ubuntu and Windows.
- Correct package metadata and document the narrow, synthetic-fixture validation scope.

### Known limits

- Device and firmware compatibility has not been established by hardware testing.
- Only the documented fixed-width table layout is supported; multiple switches, wrapped rows, and other vendor formats are not supported.
- Description redaction is not complete anonymization.
- SHA-256 digests identify file contents but do not authenticate their source.
- Multi-file output is atomic per file, not as a group.
