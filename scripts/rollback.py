"""Safe rollback helper for AgentMart.

Shows the recent commits and explains how to return to a known-good one.
It does NOT delete history. It only prints the exact commands to run,
so a rollback is always a deliberate human action.
"""

import subprocess


def _run(args: list[str]) -> str:
    result = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return (result.stdout or result.stderr).strip()


def main() -> None:
    print("AgentMart rollback helper")
    print("-" * 40)
    print("Recent commits (newest first):")
    print(_run(["log", "--oneline", "-8"]))
    print("-" * 40)
    print("Current status:")
    print(_run(["status", "--short"]) or "working tree clean")
    print("-" * 40)
    print("To undo UNCOMMITTED changes in one file:")
    print("  git checkout -- <path>")
    print()
    print("To undo ALL uncommitted changes (careful):")
    print("  git restore .")
    print()
    print("To move back to a previous commit while keeping a safety branch:")
    print("  git branch backup-before-rollback")
    print("  git reset --hard <commit_hash>")
    print()
    print("Nothing was changed by this script.")


if __name__ == "__main__":
    main()
