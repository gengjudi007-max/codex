from __future__ import annotations

import json
import unittest

from codex.services.astra_executor import ASTRA_MODEL, AgentModelConfig
from codex.services.model_orchestrator import ARTICLE_TYPES, ModelOrchestrator
from codex.services.newsroom_agents import NewsroomAgents


class FakeExecutor:
    def __init__(self, config, review):
        assert config.model == ASTRA_MODEL
        self.review = review

    def execute(self, *, instructions, task):
        data = json.loads(task)
        if "draft" in data:
            output = self.review
        elif "analysis" in data:
            output = "据资料S1，示例公司披露公告。"
        else:
            output = "资料S1：公告。"
        return {"model": ASTRA_MODEL, "response_id": "mock", "text": output, "usage": None}


class NewsroomAgentTests(unittest.TestCase):
    def setUp(self):
        self.payload = {"topic": "公司公告", "article_type": "公司分析",
                        "evidence": [{"source": "测试资料", "text": "示例公司披露公告。"}]}

    def run_workflow(self, review):
        return NewsroomAgents(lambda config: FakeExecutor(config, review)).run(self.payload)

    def test_model_policy(self):
        self.assertEqual(AgentModelConfig().model, ASTRA_MODEL)
        with self.assertRaises(ValueError):
            AgentModelConfig(model="old-model")

    def test_all_article_types_require_final_review(self):
        for article_type in ARTICLE_TYPES:
            with self.subTest(article_type=article_type):
                result = ModelOrchestrator().orchestrate(
                    "北京房企政策土地", article_type=article_type,
                    data_scope={"companies": ["A", "B"], "cities": ["北京", "上海"]})
                support = result["support_models"]
                self.assertIn("final_check", support)
                self.assertNotIn("final_check", result["suppressed_models"])
                self.assertNotIn(result["primary_model"], support)
                self.assertEqual(len(set(support)), len(support))
                self.assertLessEqual(len(support), 3)

    def test_success_requires_human_review(self):
        result = self.run_workflow(json.dumps({"verdict": "pass", "issues": [], "claims": [
            {"claim": "示例公司披露公告。", "source_id": "S1", "quote": "示例公司披露公告。"}
        ]}, ensure_ascii=False))
        self.assertEqual(result["status"], "needs_human_review")
        self.assertFalse(result["publication_authorized"])
        self.assertEqual(result["review"]["role"], "final_check")
        self.assertEqual(result["draft"]["role"], "publisher")

    def test_rejected_or_malformed_review(self):
        for review in ['{"verdict":"pass","issues":[]}', '{"verdict":"revise","issues":["来源不足"]}', "not json",
                       '{"verdict":"pass","issues":["问题"]}', '[]']:
            with self.subTest(review=review):
                result = self.run_workflow(review)
                self.assertEqual(result["status"], "revision_required")
                self.assertFalse(result["publication_authorized"])

    def test_false_evidence_link_is_rejected(self):
        for source, quote in [("S9", "示例公司披露公告。"), ("S1", "不存在的原文")]:
            with self.subTest(source=source, quote=quote):
                result = self.run_workflow(json.dumps({"verdict": "pass", "issues": [], "claims": [
                    {"claim": "示例公司披露公告。", "source_id": source, "quote": quote}
                ]}, ensure_ascii=False))
                self.assertEqual(result["status"], "revision_required")

    def test_missing_evidence_is_rejected(self):
        with self.assertRaises(ValueError):
            NewsroomAgents().run({"topic": "测试", "evidence": []})


if __name__ == "__main__":
    unittest.main()
