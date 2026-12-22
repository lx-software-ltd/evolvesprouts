"""Routine Dependabot updates open as one batch pull request."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "dependabot-batch.yml"
PRE_COMMIT = ROOT / ".pre-commit-config.yaml"
DEPENDABOT = ROOT / ".github" / "dependabot.yml"
WORKFLOWS = ROOT / ".github" / "workflows"
PIN_RE = re.compile(
    r"uses: lx-software-ltd/actions/dependabot-batch@([0-9a-f]{40}) # main \d{4}-\d{2}-\d{2}\n"
)
WORKFLOW_PIN_RE = re.compile(r"lx-software-ltd/actions/[A-Za-z0-9_.-]+@([0-9a-f]{40})")
PRE_COMMIT_REV_RE = re.compile(
    r"repo: https://github.com/lx-software-ltd/actions\n    rev: ([0-9a-f]{40})\n"
)
SHARED_ACTIONS = "lx-software-ltd/actions/*"


def workflow_pin() -> str:
    match = PIN_RE.search(WORKFLOW.read_text(encoding="utf-8"))
    if match is None:
        raise AssertionError("dependabot-batch.yml is missing a dated actions pin")
    return match.group(1)


def dependabot_config() -> dict:
    loaded = yaml.safe_load(DEPENDABOT.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise TypeError("dependabot.yml is not a mapping")
    return loaded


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

    def test_pre_commit_rev_matches_every_workflow_pin(self) -> None:
        pin = workflow_pin()
        match = PRE_COMMIT_REV_RE.search(PRE_COMMIT.read_text(encoding="utf-8"))
        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual(match.group(1), pin)

        found: set[str] = set()
        for path in sorted(WORKFLOWS.glob("*.yml")):
            found.update(WORKFLOW_PIN_RE.findall(path.read_text(encoding="utf-8")))
        self.assertEqual(found, {pin})

    def test_dependabot_keeps_the_shared_actions_pin_paired(self) -> None:
        config = dependabot_config()
        ecosystems = {
            update["package-ecosystem"]: update for update in config["updates"]
        }
        actions = ecosystems["github-actions"]
        cooldown = actions["cooldown"]
        self.assertEqual(cooldown["default-days"], 7)
        self.assertNotIn("exclude", cooldown)

        ignored = {rule["dependency-name"] for rule in actions.get("ignore", [])}
        self.assertIn(SHARED_ACTIONS, ignored)

        pre_commit = ecosystems.get("pre-commit")
        if pre_commit is not None:
            patterns = pre_commit.get("patterns", [])
            self.assertEqual(patterns, ["lx-software-ltd/actions"])
            ignored_hooks = {
                rule["dependency-name"] for rule in pre_commit.get("ignore", [])
            }
            self.assertTrue(
                "lx-software-ltd/actions" in ignored_hooks
                or SHARED_ACTIONS in ignored_hooks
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
