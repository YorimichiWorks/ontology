import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import gate
import scan


class SecurityTests(unittest.TestCase):
    def test_thresholds(self):
        for level, expected in [
            ("critical", "FAIL"),
            ("high", "FAIL"),
            ("ERROR", "FAIL"),
            ("WARNING", "WARN"),
            ("moderate", "WARN"),
            ("medium", "WARN"),
            ("low", "PASS"),
            ("INFO", "PASS"),
            (None, "FAIL"),
            ("other", "FAIL"),
        ]:
            with self.subTest(level=level):
                row = scan.finding("check", "location", level)
                data = {"tool": "semgrep", "findings": [row]}
                status, _ = gate.evaluate("semgrep", data, set())
                self.assertEqual(status, expected)

    def test_secret_requires_prior_approval(self):
        row = scan.finding("key", "file:1", "secret")
        data = {"tool": "gitleaks", "findings": [row]}
        policy = [
            {
                "tool": "gitleaks",
                "fingerprint": row["fingerprint"],
                "reason": "fixture",
                "approved_by": "reviewer",
                "expires_at": "2027-01-01",
            }
        ]
        today = date(2027, 1, 1)
        for base, expected in [([], "FAIL"), (policy, "PASS")]:
            exceptions = gate.approved(policy, base, today)
            status, _ = gate.evaluate("gitleaks", data, exceptions)
            self.assertEqual(status, expected)
        with self.assertRaises(ValueError):
            gate.approved(policy, policy, date(2027, 1, 2))
        policy[0]["approved_by"] = " "
        with self.assertRaises(ValueError):
            gate.approved(policy, policy, today)

    @patch("gate.load_policy", return_value=set())
    def test_gate_requires_jobs_and_reports(self, _policy):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.assertEqual(gate.gate(directory, "success", io.StringIO()), 1)
            for tool in gate.TOOLS:
                path = directory / f"security-{tool}" / "report.json"
                path.parent.mkdir()
                path.write_text(json.dumps({"tool": tool, "findings": []}))
            self.assertEqual(gate.gate(directory, "success", io.StringIO()), 0)
            for status in ("failure", "cancelled", "skipped"):
                self.assertEqual(gate.gate(directory, status, io.StringIO()), 1)
            path.write_text("bad-json")
            self.assertEqual(gate.gate(directory, "success", io.StringIO()), 1)

    @patch("scan.run")
    def test_no_source_in_report(self, run):
        run.return_value.stdout = json.dumps(
            {
                "paths": {"scanned": ["a.py", "b.ts", "c.tsx"]},
                "errors": [],
                "results": [
                    {
                        "check_id": "rule",
                        "path": "a.py",
                        "start": {"line": 1},
                        "extra": {"severity": "ERROR", "lines": "sensitive"},
                    }
                ],
            }
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            scan.main("semgrep", path)
            self.assertNotIn("sensitive", path.read_text())
            self.assertIn("high", path.read_text())
