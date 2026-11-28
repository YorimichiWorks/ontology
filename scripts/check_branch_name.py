"""ブランチ名の形式と、保護ブランチへの直接コミットを検査する。"""
import re
import subprocess
import sys

TYPES = (
    "feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert"
)
BRANCH_PATTERN = re.compile(rf"^(?:{TYPES})/[a-z0-9]+(?:-[a-z0-9]+)*$")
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
    if branch == "HEAD":  # rebase などの detached HEAD は対象外
        return []
    if branch in PROTECTED_BRANCHES:
        return [
            f"`{branch}` へ直接コミットできません。"
            "ブランチを切って PR 経由で取り込んでください。"
        ]
    if not BRANCH_PATTERN.match(branch):
        return [
            f"ブランチ名 `{branch}` が `<type>/<short-description>` "
            "形式ではありません（小文字・数字・ハイフンのみ）。"
        ]
    return []


def main() -> int:
    errors = validate(current_branch())
    if not errors:
        return 0
    for error in errors:
        print(error)
    print(f"  使用できる type: {TYPES.replace('|', ', ')}")
    print("  例: feat/add-search-tool")
    return 1


if __name__ == "__main__":
    sys.exit(main())
