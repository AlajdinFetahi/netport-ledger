"""Check release archives and smoke-test an installed wheel without network access.

Run after ``python -m build``. Only the Python standard library is required by
this verifier. Build dependencies belong to the separate build step.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from email.parser import Parser
from pathlib import Path
import subprocess
import tarfile
import tempfile
import tomllib
import venv
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify_archives(dist_dir: Path, version: str) -> tuple[Path, Path]:
    wheels = list(dist_dir.glob("*.whl"))
    sdists = list(dist_dir.glob("*.tar.gz"))
    require(len(wheels) == len(sdists) == 1, "Expected exactly one wheel and one source archive")
    wheel, sdist = wheels[0], sdists[0]
    require(wheel.name == f"netport_ledger-{version}-py3-none-any.whl", "Unexpected wheel name or version")
    require(sdist.name == f"netport_ledger-{version}.tar.gz", "Unexpected source archive name or version")
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        info = f"netport_ledger-{version}.dist-info"
        metadata = Parser().parsestr(archive.read(f"{info}/METADATA").decode("utf-8"))
        require(metadata["Name"] == "netport-ledger", "Wrong package name in wheel metadata")
        require(metadata["Version"] == version, "Wrong version in wheel metadata")
        require(metadata["Requires-Python"] == ">=3.11", "Unexpected Python requirement")
        require(metadata["License-Expression"] == "Apache-2.0", "Missing Apache-2.0 license expression")
        require(not metadata.get_all("Requires-Dist"), "Unexpected runtime dependencies")
        require(f"{info}/licenses/LICENSE" in names, "Wheel does not include the license")
        for source in (ROOT / "src" / "netport_ledger").rglob("*.py"):
            require(source.relative_to(ROOT / "src").as_posix() in names,
                    f"Wheel omitted {source.name}")
    with tarfile.open(sdist, "r:gz") as archive:
        prefix = f"netport_ledger-{version}/"
        names = {member.name.removeprefix(prefix) for member in archive if member.isfile()}
        required = {"LICENSE", "README.md", "pyproject.toml", "MANIFEST.in",
                    "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md"}
        for directory, pattern in (("examples", "*.txt"), ("tests", "*.py"),
                                   ("docs", "*.md"), ("scripts", "*.py")):
            required.update(path.relative_to(ROOT).as_posix()
                            for path in (ROOT / directory).rglob(pattern))
        require(required <= names, "Source archive omitted: " + ", ".join(sorted(required - names)))
    return wheel, sdist


def smoke_test(wheel: Path, version: str) -> None:
    with tempfile.TemporaryDirectory(prefix="netport-wheel-") as temporary:
        work = Path(temporary)
        environment = work / "venv"
        venv.EnvBuilder(with_pip=True).create(environment)
        binary_dir = environment / ("Scripts" if os.name == "nt" else "bin")
        python = binary_dir / ("python.exe" if os.name == "nt" else "python")
        command = binary_dir / ("netport-ledger.exe" if os.name == "nt" else "netport-ledger")
        env = dict(os.environ)
        env.pop("PYTHONPATH", None)
        env.pop("PYTHONHOME", None)
        env["PYTHONUTF8"] = "1"

        def run(arguments: list[str], expected: int = 0) -> str:
            result = subprocess.run(arguments, cwd=work, env=env, text=True,
                                    encoding="utf-8", capture_output=True, check=False)
            require(result.returncode == expected,
                    f"Command failed ({result.returncode}): {arguments}\n{result.stdout}\n{result.stderr}")
            return result.stdout

        run([str(python), "-m", "pip", "install", "--no-index", "--no-deps", str(wheel)])
        installed_path = Path(run([str(python), "-c",
                                  "import netport_ledger; print(netport_ledger.__file__)"]).strip())
        require(installed_path.is_relative_to(environment), "Smoke test imported the source checkout")
        require(version in run([str(command), "--version"]), "Installed CLI reports the wrong version")
        before, after = (ROOT / "examples" / name for name in ("before.txt", "after.txt"))
        run([str(command), "compare", str(before), str(after),
             "--json", "comparison.json", "--html", "comparison.html"])
        comparison = json.loads((work / "comparison.json").read_text(encoding="utf-8"))
        require(comparison["summary"]["changes"] == 3, "Installed comparison did not detect the demo changes")
        require("<!doctype html>" in (work / "comparison.html").read_text(encoding="utf-8").lower(),
                "Installed command did not produce HTML")
        run([str(command), "compare", str(before), str(after), "--fail-on", "high"], expected=1)
        run([str(command), "compare", str(before), str(before), "--fail-on", "high"])
        run([str(command), "inventory", str(after), "--csv", "inventory.csv", "--json", "inventory.json"])
        json.loads((work / "inventory.json").read_text(encoding="utf-8"))
        with (work / "inventory.csv").open(encoding="utf-8-sig", newline="") as stream:
            require(len(list(csv.DictReader(stream))) == 4, "Installed inventory should contain four demo ports")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    try:
        wheel, sdist = verify_archives(args.dist_dir.resolve(), version)
        smoke_test(wheel, version)
        checksums = "".join(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
                            for path in sorted((wheel, sdist)))
        (args.dist_dir / "SHA256SUMS").write_text(checksums, encoding="ascii")
    except (ValueError, KeyError, OSError, zipfile.BadZipFile, tarfile.TarError) as exc:
        parser.exit(1, f"Distribution verification failed: {exc}\n")
    print(f"Verified wheel, source archive, clean installation, CLI, and SHA-256 checksums for {version}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
