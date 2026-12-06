"""保護ブランチへの直接コミットを検査する pre-commit フック。"""

import subprocess
import sys

PROTECTED_BRANCHES = ("main", "master")


def current_branch() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def validate(branch: str) -> list[str]:
    if branch in PROTECTED_BRANCHES:
        return [
            (
                f"`{branch}` へ直接コミットできません。"
                "ブランチを切って PR 経由で取り込んでください。"
            )
        ]
    return []


def main() -> int:
    errors = validate(current_branch())
    for error in errors:
        print(error)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
