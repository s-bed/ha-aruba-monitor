"""Package a validated development push without executing its code."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from .prepare_prerelease import MANIFEST, SHA, git, package_snapshot, text_git
from .prepare_release import version_tuple


def package(root: Path, head: str, source_run: int, sequence: int, output: Path) -> dict[str, str]:
    """Build an immutable prerelease for one Hassfest push run."""
    if not SHA.fullmatch(head) or source_run < 1 or sequence < 1:
        raise ValueError("A full source SHA and positive Hassfest run ID and number are required")
    git(root, "fetch", "--no-tags", "origin", head)
    if text_git(root, "rev-parse", "FETCH_HEAD^{commit}") != head:
        raise ValueError("Fetched commit differs from the validated source")
    manifest = json.loads(git(root, "show", f"{head}:{MANIFEST}"))
    major, minor, patch = version_tuple(manifest["version"])
    version = f"{major}.{minor}.{patch + 1}-dev.{sequence}"
    tag = f"v{version}"

    base = text_git(root, "rev-parse", "HEAD")
    tagged = None
    if text_git(root, "tag", "--list", tag):
        tagged = text_git(root, "rev-parse", f"refs/tags/{tag}^{{commit}}")
        base = text_git(root, "rev-parse", f"{tagged}^1")
        git(root, "merge-base", "--is-ancestor", base, "HEAD")
    message = f"Development build {tag}\n\nAruba-Dev-Source: {head}\nAruba-Dev-Hassfest-Run: {source_run}"
    commit = package_snapshot(root, head, base, version, message, output)
    if tagged is not None and tagged != commit:
        raise ValueError("Existing development tag does not match this build")
    return {"sha": commit, "tag": tag}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("head")
    parser.add_argument("source_run", type=int)
    parser.add_argument("sequence", type=int)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        result = package(Path.cwd(), args.head, args.source_run, args.sequence, args.archive)
    except OSError, TypeError, ValueError, KeyError, subprocess.CalledProcessError:
        raise SystemExit(
            "Development build failed; check source metadata, runtime paths and Git refs."
        ) from None
    for key, value in result.items():
        print(f"{key}={value}")
