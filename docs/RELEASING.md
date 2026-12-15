# Releasing NetPort Ledger

## What the workflow checks

The `Python CI` workflow installs the package and runs its tests and both CLI
commands on **Ubuntu and Windows with Python 3.11, 3.12, 3.13, and 3.14**. A
passing workflow is evidence for those combinations, not for all network
equipment or all operating systems.

After all eight test jobs pass, the packaging job builds a source distribution
and a wheel. The source distribution includes documentation, tests, scripts,
and synthetic examples. The wheel includes the runtime Python package and the
Apache-2.0 license. `twine check --strict` validates distribution metadata.

`scripts/verify_dist.py` checks the archive contents and metadata, installs the
wheel with `--no-index --no-deps` into a fresh virtual environment outside the
source checkout, and runs the installed commands against the synthetic
examples. It also checks the threshold exit status and writes `SHA256SUMS`.

## Preparing a release

1. Set the same new version in `pyproject.toml` and
   `src/netport_ledger/__init__.py`.
2. Update `CHANGELOG.md` and add `docs/releases/vX.Y.Z.md` with the features,
   verified behavior, and remaining limitations of that version.
3. Make sure the working tree contains only intended public files. Keep actual
   infrastructure captures and reports private.
4. Push the prepared commit to `main` with a message that starts with
   `release:`, for example `release: NetPort Ledger v0.1.0`.
5. Watch `Python CI` and confirm the **Publish the requested release** job
   succeeds. Then inspect the release URL, tag, and attached assets.

Ordinary commits and pull requests run CI but do not publish releases. There is
no automatic version bump or scheduled publication. The first formal release
is `v0.1.0`; an earlier version string in an untagged prototype does not create
a GitHub Release.

## Publication controls

Only the publish job receives `contents: write`, and only for a push to `main`
whose commit message explicitly requests a release. Other jobs have read-only
repository permissions. Actions are pinned to reviewed commit SHAs. Checkout
does not persist credentials, and no personal access token is required.

The publish job downloads the distribution artifact from the **same workflow
run**, verifies its checksums, and creates the version tag at that run's exact
`GITHUB_SHA`. A different existing tag target aborts publication. It creates a
draft, uploads the wheel, source archive, and checksums, verifies the expected
asset list, then publishes. GitHub also supplies its standard source ZIP and
tar archive links for the tag.

Existing releases are never overwritten, including existing drafts. A failed
upload can leave a draft; inspect that draft and its tag before any manual
recovery. Do not delete or replace an already published release to hide a bug;
fix it and release a new version.

## Local verification

From the repository root with Python 3.11 or later:

```bash
python -m pip install build twine
python -m build
python -m twine check --strict dist/*
python scripts/verify_dist.py
```

Build tools can need network access when first installed. The wheel's runtime
has no external dependencies, and the clean-install verifier itself does not
download packages. Start with an empty `dist` directory when preparing a new
version; the verifier rejects ambiguous archives from multiple versions.

The release workflow publishes to GitHub only. It does not publish to PyPI or
submit applications to external programs.

## References

- [GitHub CLI: creating releases](https://cli.github.com/manual/gh_release_create)
- [GitHub CLI: publishing a draft](https://cli.github.com/manual/gh_release_edit)
- [Setuptools project configuration and SPDX licensing](https://setuptools.pypa.io/en/latest/userguide/pyproject_config.html)
