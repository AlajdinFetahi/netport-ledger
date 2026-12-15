"""Validate report destinations and replace each completed output atomically."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path


class OutputError(ValueError):
    """A report destination would overwrite input or conflict with another output."""


def _resolve(path: Path) -> Path:
    try:
        try:
            # Non-strict resolve stopped raising for symlink loops in Python
            # 3.13. Resolve existing paths strictly on every supported version.
            return path.resolve(strict=True)
        except FileNotFoundError:
            # Report files and their parent directories may legitimately be new.
            return path.resolve(strict=False)
    except RuntimeError as exc:
        # Python 3.11/3.12 report a symlink loop as RuntimeError, later versions
        # may raise OSError instead (which the CLI already handles).
        raise OutputError(f"Cannot resolve report destination: {path}") from exc


def _same_path(left: Path, right: Path) -> bool:
    if _resolve(left) == _resolve(right):
        return True
    return left.exists() and right.exists() and left.samefile(right)


def validate_outputs(inputs: list[Path], outputs: list[Path]) -> None:
    """Check all destinations before any report or parent directory is written."""
    for index, output in enumerate(outputs):
        if output.is_dir():
            raise OutputError(f"Report destination is a directory: {output}")
        if any(_same_path(output, source) for source in inputs):
            raise OutputError(f"Report destination aliases an input snapshot: {output}")
        for previous in outputs[:index]:
            if _same_path(output, previous):
                raise OutputError("Each output format needs a different destination")
            if _resolve(output) in _resolve(previous).parents or _resolve(previous) in _resolve(output).parents:
                raise OutputError("One report destination cannot be inside another report file")


def write_report(path: Path, content: str) -> None:
    """Stage in the same directory; replace the output only after a full write.

    Existing report files are replaced. Replacing a symlink or hardlink replaces
    the directory entry instead of opening its target for writing. This is an
    atomic operation per output, not a transaction across several reports.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
