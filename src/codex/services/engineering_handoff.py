"""Offline Git-backed handoffs for parallel engineering work.

This is a coordination/preflight tool, not an agent launcher, authentication
mechanism, sandbox, CI service or approval system.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

MANIFEST = "config/engineering-handoff.json"
INTEGRATION = "upgrade/newsroom-os-3-astra"
SHA = re.compile(r"[0-9a-f]{40}")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, encoding="utf-8", errors="strict",
        timeout=30, check=False,
    )
    if proc.returncode:
        raise ValueError("Git command failed: " + args[0])
    return proc.stdout


def _strings(value: Any, name: str) -> list[str]:
    if not isinstance(value, list) or not value or any(
        not isinstance(v, str) or not v.strip() for v in value
    ):
        raise ValueError(f"{name} must be a nonempty list of strings")
    return value


def _paths(value: Any, name: str) -> list[str]:
    paths = _strings(value, name)
    for path in paths:
        if not re.fullmatch(r"(?:src/codex/|tests/|docs/)[A-Za-z0-9_./-]+", path):
            raise ValueError(f"Invalid task path: {path}")
        if any(part in ("", ".", "..") for part in path.split("/")):
            raise ValueError(f"Invalid task path: {path}")
    if len(paths) != len(set(paths)):
        raise ValueError(f"Duplicate path in {name}")
    return paths


def validate_manifest(data: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("Unsupported manifest schema")
    if data.get("integration_branch") != INTEGRATION:
        raise ValueError("Unexpected integration branch")
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("No engineering tasks")
    result: dict[str, dict[str, Any]] = {}
    owned: set[str] = set()
    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError("Invalid task")
        identifier = task.get("id")
        if not isinstance(identifier, str) or not SLUG.fullmatch(identifier) or identifier in result:
            raise ValueError("Invalid or duplicate task id")
        if task.get("engine") not in ("codex", "antigravity"):
            raise ValueError("Invalid task engine")
        if not isinstance(task.get("goal"), str) or not task["goal"].strip():
            raise ValueError("Task goal is required")
        paths = _paths(task.get("paths"), "paths")
        required = _paths(task.get("required_changes"), "required_changes")
        if not set(required) <= set(paths):
            raise ValueError("Required changes must be within task scope")
        overlap = owned.intersection(paths)
        if overlap:
            raise ValueError("Overlapping task ownership: " + ", ".join(sorted(overlap)))
        _strings(task.get("acceptance"), "acceptance")
        if not any(p.startswith("tests/") for p in required):
            raise ValueError("A required regression-test path is mandatory")
        owned.update(paths)
        result[identifier] = task
    return result


def load_at(repo: Path, base_sha: str) -> dict[str, dict[str, Any]]:
    if not SHA.fullmatch(base_sha):
        raise ValueError("Pin a full lowercase 40-character Git commit SHA")
    # Read the contract from the pinned commit, never from mutable worker files.
    # The integration coordinator independently confirms this SHA belongs to the
    # approved integration branch before issuing or accepting a handoff.
    raw = git(repo, "show", f"{base_sha}:{MANIFEST}")
    return validate_manifest(json.loads(raw))


def plan(repo: Path, base_sha: str, task_id: str) -> dict[str, Any]:
    task = load_at(repo, base_sha).get(task_id)
    if task is None:
        raise ValueError("Unknown task id")
    branch = f"eng/{task['engine']}/{task_id}"
    return {
        "task_id": task_id,
        "engine": task["engine"],
        "base_sha": base_sha,
        "integration_branch": INTEGRATION,
        "worker_branch": branch,
        "goal": task["goal"],
        "paths": task["paths"],
        "required_changes": task["required_changes"],
        "acceptance": task["acceptance"],
        "instructions": [
            "Start from the pinned SHA on the designated worker branch.",
            "Change only the listed repository-relative files; ask the coordinator to change the contract if shared files are required.",
            "Use public or synthetic fixtures only. Do not transfer confidential reporting sources, local databases, or credentials.",
            "Run the specified tests and record actual results and live-interface limitations.",
            "Run the offline scope check; submit a separate PR against the integration branch for independent review.",
            "Do not merge, publish, deploy, create paid resources or change permissions.",
        ],
        "launch_authorized": False,
        "integration_approved": False,
    }


def check(repo: Path, base_sha: str, task_id: str) -> dict[str, Any]:
    assignment = plan(repo, base_sha, task_id)
    head = git(repo, "rev-parse", "HEAD").strip()
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip()
    if branch != assignment["worker_branch"]:
        raise ValueError("Wrong worker branch: " + branch)
    if git(repo, "status", "--porcelain", "-z", "--untracked-files=all"):
        raise ValueError("Commit or remove working-tree changes before handoff")
    git(repo, "merge-base", "--is-ancestor", base_sha, head)
    # Disable rename detection so both the old and new paths are checked.
    changed = sorted(filter(None, git(
        repo, "diff", "--name-only", "-z", "--no-renames", base_sha, head, "--"
    ).split("\0")))
    if not changed:
        raise ValueError("No committed changes to hand off")
    outside = set(changed) - set(assignment["paths"])
    if outside:
        raise ValueError("Changes outside task scope: " + ", ".join(sorted(outside)))
    missing = set(assignment["required_changes"]) - set(changed)
    if missing:
        raise ValueError("Missing required changes: " + ", ".join(sorted(missing)))
    for path in changed:
        # Do not accept deletions, symlinks or submodules as deliverable files.
        entry = git(repo, "ls-tree", head, "--", path)
        if not entry.startswith(("100644 blob ", "100755 blob ")):
            raise ValueError("Expected a regular committed file: " + path)
    return {
        "task_id": task_id,
        "base_sha": base_sha,
        "head_sha": head,
        "branch": branch,
        "changed_paths": changed,
        "scope_check": "passed",
        "tests_verified": False,
        "ci_verified": False,
        "integration_approved": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "check"))
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--task", required=True)
    args = parser.parse_args()
    try:
        result = (plan if args.action == "plan" else check)(args.repo, args.base_sha, args.task)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"handoff rejected: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
