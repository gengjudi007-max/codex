import json
import unittest

from codex.services.research_planner import ResearchPlanner, validate_plan


def task(tid, depends=None, evidence=None, priority="high"):
    return {"id": tid, "question": "核查原始公告", "source_type": "exchange_filing",
            "priority": priority, "depends_on": depends or [],
            "evidence_ids": evidence or [], "deliverable": "公告日期及原文"}


class PlannerTests(unittest.TestCase):
    def test_topological_order(self):
        plan = validate_plan({"objective": "研究", "tasks": [
            task("T2", ["T1"]), task("T1", priority="low")]}, set())
        self.assertEqual([t["id"] for t in plan["tasks"]], ["T1", "T2"])
        self.assertFalse(plan["tool_execution_authorized"])

    def test_invalid_plans(self):
        for tasks in [[task("T1", ["T1"])], [task("T1", ["T2"]), task("T2", ["T1"])],
                      [task("T1", evidence=["S9"])], [task("T1"), task("T1")],
                      [{**task("T1"), "source_type": "shell"}]]:
            with self.subTest(tasks=tasks), self.assertRaises(ValueError):
                validate_plan({"objective": "研究", "tasks": tasks}, {"S1"})

    def test_executor_and_no_evidence_mode(self):
        class Fake:
            def execute(self, *, instructions, task):
                assert json.loads(task)["evidence"] == []
                return {"text": json.dumps({"objective": "研究", "tasks": [
                    {"id": "T1", "question": "政策变化", "source_type": "official_policy",
                     "priority": "high", "depends_on": [], "evidence_ids": [],
                     "deliverable": "政策原文"}]})}
        result = ResearchPlanner(lambda config: Fake()).plan({"topic": "政策研究"})
        self.assertEqual(result["tasks"][0]["status"], "proposed")
        self.assertFalse(result["tool_execution_authorized"])


if __name__ == "__main__":
    unittest.main()
