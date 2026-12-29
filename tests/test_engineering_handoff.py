import copy
import io
from contextlib import redirect_stdout
from unittest.mock import patch
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from codex.services.engineering_handoff import MANIFEST, check, git, plan, validate_manifest

ROOT = Path(__file__).resolve().parents[1]
TASK = "exchange-disclosures"
SOURCE = "src/codex/services/exchange_disclosure_connector.py"
TEST = "tests/test_exchange_disclosure_connector.py"


class EngineeringHandoffTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        git(self.repo, "init")
        git(self.repo, "config", "user.email", "test@example.invalid")
        git(self.repo, "config", "user.name", "Test")
        self.manifest = json.loads((ROOT / MANIFEST).read_text(encoding="utf-8"))
        self.write(MANIFEST, json.dumps(self.manifest))
        self.write("README.md", "original\n")
        self.commit()
        self.base = git(self.repo, "rev-parse", "HEAD").strip()
        self.assignment = plan(self.repo, self.base, TASK)
        git(self.repo, "checkout", "-b", self.assignment["worker_branch"])

    def write(self, path, content):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    def commit(self):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-m", "test snapshot")

    def valid_change(self):
        self.write(SOURCE, "# module\n")
        self.write(TEST, "# regression\n")
        self.commit()

    def test_manifest_scopes_are_disjoint(self):
        tasks = validate_manifest(self.manifest)
        self.assertEqual(set(tasks), {"land-review-resolution", TASK, "policy-monitor", "reits-monitor"})
        altered = copy.deepcopy(self.manifest)
        altered["tasks"][1]["paths"].append(altered["tasks"][0]["paths"][0])
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            validate_manifest(altered)

    def test_plan_pins_base_and_is_not_launch_authorization(self):
        self.assertEqual(self.assignment["engine"], "antigravity")
        self.assertEqual(self.assignment["base_sha"], self.base)
        self.assertEqual(self.assignment["worker_branch"], "eng/antigravity/exchange-disclosures")
        self.assertFalse(self.assignment["launch_authorized"])
        with self.assertRaisesRegex(ValueError, "40-character"):
            plan(self.repo, "HEAD", TASK)

    def test_success_is_only_scope_verification(self):
        self.valid_change()
        receipt = check(self.repo, self.base, TASK)
        self.assertEqual(receipt["scope_check"], "passed")
        self.assertEqual(receipt["changed_paths"], sorted([SOURCE, TEST]))
        self.assertFalse(receipt["tests_verified"])
        self.assertFalse(receipt["ci_verified"])
        self.assertFalse(receipt["integration_approved"])

    def test_original_cli_plan_and_check(self):
        from codex.cli import main
        self.valid_change()
        for action in ("plan", "check"):
            args = ["codex", "engineering-handoff", action, "--repo", str(self.repo),
                    "--base-sha", self.base, "--task", TASK]
            output = io.StringIO()
            with patch("sys.argv", args), redirect_stdout(output):
                main()
            result = json.loads(output.getvalue())
            self.assertEqual(result["task_id"], TASK)
            self.assertFalse(result["integration_approved"])

    def test_contract_cannot_be_widened_in_worker_branch(self):
        self.valid_change()
        self.manifest["tasks"][1]["paths"].append("README.md")
        self.write(MANIFEST, json.dumps(self.manifest))
        self.write("README.md", "out of scope\n")
        self.commit()
        with self.assertRaisesRegex(ValueError, "outside task scope"):
            check(self.repo, self.base, TASK)

    def test_wrong_branch_dirty_tree_and_no_changes(self):
        with self.assertRaisesRegex(ValueError, "No committed"):
            check(self.repo, self.base, TASK)
        self.valid_change()
        self.write("untracked.txt", "dirty\n")
        with self.assertRaisesRegex(ValueError, "working-tree"):
            check(self.repo, self.base, TASK)
        (self.repo / "untracked.txt").unlink()
        git(self.repo, "checkout", "-b", "wrong-branch")
        with self.assertRaisesRegex(ValueError, "Wrong worker branch"):
            check(self.repo, self.base, TASK)

    def test_required_regression_file(self):
        self.write(SOURCE, "# module\n")
        self.commit()
        with self.assertRaisesRegex(ValueError, "Missing required changes"):
            check(self.repo, self.base, TASK)

    def test_rename_outside_scope(self):
        self.valid_change()
        (self.repo / "docs").mkdir()
        git(self.repo, "mv", "README.md", "docs/exchange-disclosure-connector.md")
        self.commit()
        with self.assertRaisesRegex(ValueError, "outside task scope"):
            check(self.repo, self.base, TASK)

    def test_symlink_is_rejected(self):
        self.valid_change()
        (self.repo / SOURCE).unlink()
        (self.repo / SOURCE).symlink_to(Path("../../../../README.md"))
        self.commit()
        with self.assertRaisesRegex(ValueError, "regular committed file"):
            check(self.repo, self.base, TASK)

    def test_manifest_rejects_parent_paths_and_no_required_test(self):
        altered = copy.deepcopy(self.manifest)
        altered["tasks"][1]["paths"].append("docs/../README.md")
        with self.assertRaisesRegex(ValueError, "Invalid task path"):
            validate_manifest(altered)
        altered = copy.deepcopy(self.manifest)
        altered["tasks"][1]["required_changes"] = [SOURCE]
        with self.assertRaisesRegex(ValueError, "regression-test"):
            validate_manifest(altered)


if __name__ == "__main__":
    unittest.main()
