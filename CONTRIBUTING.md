# Contributing

Contributions of synthetic test fixtures, parser edge cases, documentation, and read-only device-output parsers are welcome.

1. Open an issue before proposing substantial changes.
2. Never publish actual infrastructure output without sanitizing IPs, hostnames, user names, serial numbers, MAC addresses, and private interface descriptions.
3. Include a regression test for bugs and parser changes.
4. Run `python -m unittest discover -s tests -v` after installing locally with `python -m pip install -e .`.
5. Explain tested vendor/device/software versions in pull requests.

Device credential collection, network scanning, and device configuration writes are out of scope. Contributions are under Apache-2.0.
