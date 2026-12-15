# Security policy

NetPort Ledger processes local text captures and writes local reports. It does not contact network equipment or accept device credentials. Installation and development tools may use the network to download dependencies.

## Reporting a vulnerability

Send a concise report to **info@vendenis.com**, maintained by Vendenis Technologies, with the subject `NetPort Ledger security report`. Include the affected version, impact, and a minimal synthetic reproduction. Do not email production captures, access tokens, or device credentials.

If GitHub's private vulnerability reporting option is available in the repository's Security tab, you may use it instead. This document does not assume that option is enabled. Do not disclose exploitable details or sensitive captures in a public issue before contacting the maintainer.

This is an early project without a guaranteed response-time or enterprise support commitment. Include a safe way to contact you for clarification.

## Handling captures and reports

A switch status table can expose port descriptions, VLAN assignments, locations, or topology. Store real captures and generated reports in an appropriately restricted local directory. The repository's ignored directories help prevent accidental commits, but they do not encrypt data or enforce access permissions.

`--redact-descriptions` removes interface descriptions from console and report output. It does **not** remove port identifiers, VLANs, source filenames, file digests, or other fields. It does not modify the original capture. Review output before sharing it.

HTML output escapes input values and uses no remote assets. CSV output prefixes formula-like values with an apostrophe for safer spreadsheet use. JSON retains field values except when description redaction is requested; downstream consumers must apply their own context-appropriate escaping.

## Input and file integrity

The parser rejects unsupported, incomplete, or paginated tables rather than intentionally producing a partial inventory. This validation is limited to the supported text format. It does not establish that the table came from a real switch or that the input is truthful.

A report's SHA-256 value identifies the exact input bytes read for parsing. It is not a digital signature, proof of device identity, or a trusted timestamp.

The CLI checks output paths against input files and against other output destinations, including filesystem aliases it can resolve. Each report is written via a temporary file and replaced atomically. A command producing several files is **not a transaction across all files**: a later write can fail after an earlier report has been saved. Run the tool only in directories whose contents and permissions you control; filesystem checks do not defend against an attacker concurrently changing those paths.

Severity labels describe review priority, not a verified outage or security incident. Confirm operational conclusions against the actual device and approved change window.
