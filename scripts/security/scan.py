"""Keep scanner output private. Publish only finding identifiers and locations."""

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import tomllib
import urllib.request
from pathlib import Path

BACKEND = Path("application/backend")
POLICY = Path(__file__).resolve().parents[2] / ".security"


def run(*args, cwd=".", codes=(0,)):
    result = subprocess.run(
        args, check=False, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    )
    if result.returncode not in codes:
        raise ValueError("scanner failed")
    return result


def osv_level(identifier):
    if not re.fullmatch(r"[A-Za-z0-9-]+", identifier):
        return "unknown"
    try:
        url = f"https://api.osv.dev/v1/vulns/{identifier}"
        with urllib.request.urlopen(url, timeout=5) as response:
            return json.load(response)["database_specific"]["severity"]
    except (OSError, KeyError, ValueError):
        return "unknown"


def python_packages():
    run("uv", "lock", "--check", "--no-config", cwd=BACKEND)
    pins = []
    for item in tomllib.loads((BACKEND / "uv.lock").read_text())["package"]:
        if item["source"] == {"virtual": "."}:
            continue
        if item["source"] != {"registry": "https://pypi.org/simple"}:
            raise ValueError("unsupported dependency source")
        pin = f"{item['name']}=={item['version']}"
        if not re.fullmatch(r"[\w.-]+==[\w.+!-]+", pin):
            raise ValueError("invalid pin")
        pins.append(pin)
    if not pins:
        raise ValueError("empty lock")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "pins.txt"
        path.write_text("\n".join(pins))
        result = run(
            "pip-audit",
            "--strict",
            "--disable-pip",
            "--no-deps",
            "-r",
            path,
            "-f",
            "json",
            codes=(0, 1),
        )
    deps = json.loads(result.stdout)["dependencies"]
    if len(deps) != len(pins) or any("skip_reason" in d for d in deps):
        raise ValueError("incomplete audit")
    for dep in deps:
        for issue in dep["vulns"]:
            key = issue["id"]
            yield key, f"{dep['name']}@{dep['version']}", osv_level(key)
    check_status(result, any(d["vulns"] for d in deps))


def check_status(result, findings):
    if result.returncode != int(bool(findings)):
        raise ValueError("inconsistent exit status")


def scan(tool):
    if tool == "pip-audit":
        yield from python_packages()
    elif tool == "npm-audit":
        result = run(
            "npm",
            "audit",
            "--json",
            "--package-lock-only",
            "--ignore-scripts",
            "--include=dev",
            "--audit-level=info",
            "--registry=https://registry.npmjs.org",
            cwd="application/frontend",
            codes=(0, 1),
        )
        data = json.loads(result.stdout)
        issues = data["vulnerabilities"]
        if "error" in data or not data["metadata"]["dependencies"]["total"]:
            raise ValueError("incomplete audit")
        check_status(result, issues)
        for name, issue in issues.items():
            ids = [str(v["source"]) for v in issue["via"] if isinstance(v, dict)]
            yield (
                "npm-" + "-".join(sorted(ids) or ["indirect"]),
                name + "@" + issue["range"],
                issue.get("severity"),
            )
    elif tool == "semgrep":
        result = run(
            "semgrep",
            "scan",
            "--config",
            POLICY / "semgrep.yml",
            "--metrics=off",
            "--disable-version-check",
            "--disable-nosem",
            "--strict",
            "--json",
            "application",
        )
        data = json.loads(result.stdout)
        paths = data["paths"]["scanned"]
        if data["errors"] or not all(
            any(p.endswith(ext) for p in paths) for ext in [".py", ".ts", ".tsx"]
        ):
            raise ValueError("incomplete scan")
        for item in data["results"]:
            yield (
                item["check_id"],
                f"{item['path']}:{item['start']['line']}",
                item["extra"].get("severity"),
            )
    elif tool == "bandit":
        result = run(
            "bandit",
            "-q",
            "-r",
            "application/backend/src",
            "--ignore-nosec",
            "-f",
            "json",
            codes=(0, 1),
        )
        data = json.loads(result.stdout)
        if data["errors"] or not data["metrics"]["_totals"]["loc"]:
            raise ValueError("incomplete scan")
        check_status(result, data["results"])
        for item in data["results"]:
            yield (
                item["test_id"],
                f"{item['filename']}:{item['line_number']}",
                item.get("issue_severity"),
            )
    elif tool == "gitleaks":
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "leaks.json"
            result = run(
                "gitleaks",
                "git",
                "--redact=100",
                "--ignore-gitleaks-allow",
                f"--config={POLICY}/gitleaks.toml",
                "--report-format=json",
                "--report-path",
                path,
                codes=(0, 1),
            )
            leaks = json.loads(path.read_text())
            if not isinstance(leaks, list):
                raise TypeError("invalid report")
            check_status(result, leaks)
            for leak in leaks:
                yield leak["RuleID"], leak["Fingerprint"], "secret"
    else:
        raise ValueError("unsupported tool")


def finding(rule, target, severity):
    level = str(severity).lower()
    levels = {"error": "high", "warning": "medium", "moderate": "medium"}
    level = levels.get(level, level)
    if level not in {"critical", "high", "medium", "low", "info", "secret"}:
        level = "unknown"
    digest = hashlib.sha256(json.dumps([rule, target, level]).encode()).hexdigest()
    return {"rule": rule, "target": target, "level": level, "fingerprint": digest}


def main(tool, output):
    rows = [finding(*item) for item in scan(tool)]
    Path(output).write_text(json.dumps({"tool": tool, "findings": rows}, indent=2))


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        sys.exit("Scanner failed or report incomplete. Reproduce locally.")
