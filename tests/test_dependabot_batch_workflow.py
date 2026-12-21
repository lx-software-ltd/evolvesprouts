"""Routine Dependabot updates open as one batch pull request."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "dependabot-batch.yml"
PRE_COMMIT = ROOT / ".pre-commit-config.yaml"
DEPENDABOT = ROOT / ".github" / "dependabot.yml"
PIN_RE = re.compile(
    r"uses: lx-software-ltd/actions/dependabot-batch@([0-9a-f]{40}) # main \d{4}-\d{2}-\d{2}\n"
)
PRE_COMMIT_REV_RE = re.compile(
    r"repo: https://github.com/lx-software-ltd/actions\n    rev: ([0-9a-f]{40})\n"
)


def workflow_pin() -> str:
    match = PIN_RE.search(WORKFLOW.read_text(encoding="utf-8"))
    if match is None:
        raise AssertionError("dependabot-batch.yml is missing a dated actions pin")
    return match.group(1)


class DependabotBatchWorkflowTest(unittest.TestCase):
    def test_workflow_opens_one_batch(self) -> None:
        text = WORKFLOW.read_text(encoding="utf-8")
        pin = workflow_pin()
        self.assertIn("name: Dependabot Batch\n", text)
        self.assertIn("workflow_dispatch:\n", text)
        self.assertIn('cron: "15 */2 * * 1-5"', text)
        self.assertIn("permissions:\n  contents: read\n", text)
        self.assertIn("group: dependabot-batch\n", text)
        self.assertIn("cancel-in-progress: false\n", text)
        self.assertIn("runs-on: ubuntu-26.04\n", text)
        self.assertIn("actions: write\n", text)
        self.assertIn("checks: read\n", text)
        self.assertIn("contents: write\n", text)
        self.assertIn("pull-requests: write\n", text)
        self.assertIn(
            f"uses: lx-software-ltd/actions/dependabot-batch@{pin} # main ",
            text,
        )
        self.assertIn("mode: open\n", text)
        self.assertIn("start-gates: dispatch\n", text)
        self.assertNotIn("actions/checkout@", text)
        self.assertNotIn("mode: land", text)

    def test_pre_commit_rev_matches_workflow_pin(self) -> None:
        pin = workflow_pin()
        match = PRE_COMMIT_REV_RE.search(PRE_COMMIT.read_text(encoding="utf-8"))
        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual(match.group(1), pin)

    def test_dependabot_lands_actions_and_pre_commit_together(self) -> None:
        text = DEPENDABOT.read_text(encoding="utf-8")
        self.assertIn("multi-ecosystem-groups:\n", text)
        self.assertIn("actions-and-hooks:\n", text)
        self.assertIn('package-ecosystem: "pre-commit"', text)
        self.assertIn('multi-ecosystem-group: "actions-and-hooks"', text)
        self.assertGreaterEqual(
            text.count('multi-ecosystem-group: "actions-and-hooks"'), 2
        )

    def test_decisions_do_not_merge_with_dependabot(self) -> None:
        text = (ROOT / "docs" / "architecture" / "decisions.md").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("`@dependabot merge`", text)
        self.assertIn("one batch pull request", text)
        self.assertIn("The owner merges it", text)


if __name__ == "__main__":
    unittest.main()
