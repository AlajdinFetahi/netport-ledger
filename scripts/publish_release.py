"""Publish validated artifacts only for an explicit main-branch release push.

This script runs in the publish job after all CI gates. It never replaces a
release or its assets. A failed upload leaves an unpublished draft for review.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib


ROOT = Path(__file__).resolve().parents[1]


def gh(*arguments: str) -> str:
    result = subprocess.run(["gh", *arguments], check=True, capture_output=True,
                            text=True, encoding="utf-8", cwd=ROOT)
    return result.stdout


def main() -> None:
    if (os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("GITHUB_EVENT_NAME") != "push"
            or os.environ.get("GITHUB_REF") != "refs/heads/main"):
        raise RuntimeError("Release publishing requires a GitHub Actions push to main")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    if not event.get("head_commit", {}).get("message", "").startswith("release:"):
        raise RuntimeError("The push must explicitly request a release in its commit message")
    commit = os.environ["GITHUB_SHA"]
    repository = os.environ["GITHUB_REPOSITORY"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise RuntimeError("Invalid release repository or commit")
    checked_out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if checked_out != commit:
        raise RuntimeError("Refusing to release a checkout other than the tested commit")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise RuntimeError("This release workflow expects a stable numeric version")
    tag = f"v{version}"
    notes = ROOT / "docs" / "releases" / f"{tag}.md"
    if not notes.is_file() or not notes.read_text(encoding="utf-8").strip():
        raise RuntimeError(f"Missing release notes: {notes.relative_to(ROOT)}")
    dist = ROOT / "dist"
    names = {f"netport_ledger-{version}-py3-none-any.whl", f"netport_ledger-{version}.tar.gz"}
    entries = {}
    for line in (dist / "SHA256SUMS").read_text(encoding="ascii").splitlines():
        digest, name = line.split("  ", 1)
        if name not in names or name in entries or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise RuntimeError("Unexpected or duplicate checksum entry")
        entries[name] = digest
    if set(entries) != names or {path.name for path in dist.iterdir()} != names | {"SHA256SUMS"}:
        raise RuntimeError("Release artifacts do not match the verified distribution set")
    for name, digest in entries.items():
        if hashlib.sha256((dist / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"Artifact digest mismatch: {name}")
    # Paginated list calls fail closed on API/authentication errors.
    pages = json.loads(gh("api", "--paginate", "--slurp", f"repos/{repository}/releases?per_page=100"))
    if any(release["tag_name"] == tag for page in pages for release in page):
        raise RuntimeError(f"Release {tag} already exists; inspect it instead of replacing it")
    pages = json.loads(gh("api", "--paginate", "--slurp", f"repos/{repository}/tags?per_page=100"))
    existing = next((item for page in pages for item in page if item["name"] == tag), None)
    if existing is not None:
        if existing["commit"]["sha"] != commit:
            raise RuntimeError(f"Tag {tag} already points to a different commit")
    else:
        # Create the tag without force, at the exact SHA validated by this run.
        gh("api", "--method", "POST", f"repos/{repository}/git/refs",
           "-f", f"ref=refs/tags/{tag}", "-f", f"sha={commit}")
    assets = [str(dist / name) for name in sorted(names | {"SHA256SUMS"})]
    gh("release", "create", tag, *assets, "--repo", repository,
       "--verify-tag", "--target", commit, "--draft",
       "--title", f"NetPort Ledger {tag}", "--notes-file", str(notes))
    draft = json.loads(gh("release", "view", tag, "--repo", repository,
                          "--json", "isDraft,assets,tagName"))
    if not draft["isDraft"] or draft["tagName"] != tag or {asset["name"] for asset in draft["assets"]} != names | {"SHA256SUMS"}:
        raise RuntimeError("The draft release does not contain exactly the verified assets")
    target = json.loads(gh("api", f"repos/{repository}/commits/{tag}"))
    if target["sha"] != commit:
        raise RuntimeError("Release tag no longer points to the tested commit")
    gh("release", "edit", tag, "--repo", repository, "--draft=false", "--latest")
    result = json.loads(gh("release", "view", tag, "--repo", repository, "--json", "isDraft,url"))
    if result["isDraft"]:
        raise RuntimeError("Release is still a draft")
    print(f"Published {result['url']} from tested commit {commit}")


if __name__ == "__main__":
    main()
