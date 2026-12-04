"""Find merged pull requests introduced by a push to main."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

from .prepare_release import git

SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def plan(root: Path, repository: str, before: str, after: str) -> list[dict]:
    """Match first-parent commits to GitHub's exact merge commit records."""
    if not SHA.fullmatch(before) or not SHA.fullmatch(after):
        raise ValueError("A push must provide full before and after commit SHAs")
    git(root, "merge-base", "--is-ancestor", before, after)
    git(root, "merge-base", "--is-ancestor", after, "HEAD")
    commits = git(root, "rev-list", "--first-parent", "--reverse", f"{before}..{after}").splitlines()
    releases = []
    for sha in commits:
        response = subprocess.run(
            ["gh", "api", "--paginate", "--slurp", f"repos/{repository}/commits/{sha}/pulls?per_page=100"],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
        for page in json.loads(response.stdout):
            for pr in page:
                if (
                    pr["merged_at"]
                    and pr["merge_commit_sha"] == sha
                    and pr["base"]["ref"] == "main"
                    and pr["base"]["repo"]["full_name"].lower() == repository.lower()
                ):
                    releases.append({"pr": pr["number"], "sha": sha})
    return releases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository")
    parser.add_argument("before")
    parser.add_argument("after")
    args = parser.parse_args()
    try:
        print(json.dumps(plan(Path.cwd(), args.repository, args.before, args.after)))
    except OSError, KeyError, ValueError, subprocess.CalledProcessError:
        raise SystemExit("Could not identify merged pull requests for the pushed main range.") from None
