"""Aggregate required reports without rendering untrusted text in Markdown."""

import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

from scan import finding

TOOLS = ("semgrep", "gitleaks", "npm-audit", "pip-audit", "bandit")
BLOCK = ("critical", "high", "secret", "unknown")
COLUMNS = (*BLOCK, "medium", "low", "info", "excepted")
POLICY = Path(".security/exceptions.json")


def approved(current, base, today):
    result = set()
    seen = set()
    if not isinstance(current, list) or not isinstance(base, list):
        raise TypeError
    for entry in current:
        key = (entry["tool"], entry["fingerprint"])
        valid = re.fullmatch("[a-f0-9]{64}", key[1])
        if key in seen or key[0] not in TOOLS or not valid:
            raise ValueError
        seen.add(key)
        for field in ("reason", "approved_by"):
            if not isinstance(entry[field], str) or not entry[field].strip():
                raise ValueError
        if date.fromisoformat(entry["expires_at"]) < today:
            raise ValueError
        if entry in base:
            result.add(key)
    return result


def load_policy():
    current = json.loads(POLICY.read_text())
    sha = os.getenv("BASE_SHA")
    base = current
    if sha:
        exists = subprocess.check_output(["git", "ls-tree", sha, "--", str(POLICY)])
        base = []
        if exists:
            content = subprocess.check_output(["git", "show", f"{sha}:{POLICY}"])
            base = json.loads(content)
    return approved(current, base, datetime.now(UTC).date())


def evaluate(tool, report, exceptions):
    counts = Counter()
    if report["tool"] != tool or not isinstance(report["findings"], list):
        raise ValueError
    for row in report["findings"]:
        fields = ("rule", "target", "level")
        if not all(isinstance(row[k], str) and row[k] for k in fields):
            raise ValueError
        if row != finding(row["rule"], row["target"], row["level"]):
            raise ValueError
        if (tool == "gitleaks") != (row["level"] == "secret"):
            raise ValueError
        exempt = (tool, row["fingerprint"]) in exceptions
        counts["excepted" if exempt else row["level"]] += 1
    status = "WARN" if counts["medium"] else "PASS"
    if any(counts[level] for level in BLOCK):
        status = "FAIL"
    return status, counts


def gate(directory, result, summary):
    failed = result != "success"
    print("## Security Gate", file=summary)
    if failed:
        print("Required scan jobs did not all succeed.", file=summary)
    try:
        exceptions = load_policy()
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError):
        print("Invalid or expired exception policy.", file=summary)
        exceptions = set()
        failed = True
    print("|Tool|" + "|".join(COLUMNS) + "|Status|", file=summary)
    print("|---" * (len(COLUMNS) + 2) + "|", file=summary)
    for tool in TOOLS:
        path = directory / f"security-{tool}" / "report.json"
        try:
            status, counts = evaluate(tool, json.loads(path.read_text()), exceptions)
            values = [str(counts[k]) for k in COLUMNS]
        except (ValueError, KeyError, TypeError, OSError):
            status, values = "ERROR", ["-"] * len(COLUMNS)
        failed |= status in ("ERROR", "FAIL")
        print(f"|{tool}|" + "|".join(values) + f"|{status}|", file=summary)
    print("\n**FAIL**" if failed else "\n**PASS**", file=summary)
    return int(failed)


if __name__ == "__main__":
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        sys.exit(gate(Path(sys.argv[1]), sys.argv[2], summary))
