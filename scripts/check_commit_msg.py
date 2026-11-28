"""Conventional Commits 形式かを検査する commit-msg フック。"""
import re
import sys
from pathlib import Path

TYPES = (
    "feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert"
)
HEADER_PATTERN = re.compile(
    rf"^(?:{TYPES})(?:\([a-z0-9_\-./]+\))?!?: \S.*$"
)
MAX_HEADER_LENGTH = 72
SKIP_PREFIXES = ("Merge ", "Revert ", "fixup! ", "squash! ")


def validate(message: str) -> list[str]:
    lines = [
        line for line in message.splitlines()
        if not line.startswith("#")
    ]
    header = lines[0] if lines else ""
    if header.startswith(SKIP_PREFIXES):
        return []
    errors = []
    if not HEADER_PATTERN.match(header):
        errors.append(
            "1行目は `<type>(<scope>): <subject>` 形式にしてください。"
        )
    if len(header) > MAX_HEADER_LENGTH:
        errors.append(
            f"1行目は{MAX_HEADER_LENGTH}文字以内にしてください。"
        )
    if len(lines) > 1 and lines[1].strip():
        errors.append("1行目と本文の間に空行を入れてください。")
    return errors


def main() -> int:
    message = Path(sys.argv[1]).read_text(encoding="utf-8")
    errors = validate(message)
    if not errors:
        return 0
    print("コミットメッセージが Conventional Commits に違反しています:")
    for error in errors:
        print(f"  - {error}")
    print(f"  使用できる type: {TYPES.replace('|', ', ')}")
    print("  例: fix(visualization): handle empty projects.ttl")
    return 1


if __name__ == "__main__":
    sys.exit(main())
