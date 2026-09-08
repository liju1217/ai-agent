import json
import os
import tempfile
import unittest

from config import settings
from knowledge_base.project_manager import ProjectManager
from knowledge_base.rule_engine import RuleEngine
from utils.json_utils import extract_json


class TemporaryDataTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_dirs = (
            settings.DATA_DIR,
            settings.PROJECTS_DIR,
            settings.MEMORIES_DIR,
        )
        settings.DATA_DIR = self.temp_dir.name
        settings.PROJECTS_DIR = os.path.join(self.temp_dir.name, "projects")
        settings.MEMORIES_DIR = os.path.join(self.temp_dir.name, "memories")
        self.manager = ProjectManager()

    def tearDown(self):
        settings.DATA_DIR, settings.PROJECTS_DIR, settings.MEMORIES_DIR = self.original_dirs
        self.temp_dir.cleanup()


class ProjectSchemaTests(TemporaryDataTestCase):
    def test_legacy_project_is_extended_without_losing_content(self):
        legacy = {
            "id": "legacy",
            "name": "旧项目",
            "created_at": "2026-01-01",
            "updated_at": "2026-01-01",
            "project_profile": {"genre": "悬疑"},
            "chapters": [{"number": 1, "title": "开端", "content": "正文"}],
        }
        os.makedirs(settings.PROJECTS_DIR, exist_ok=True)
        with open(os.path.join(settings.PROJECTS_DIR, "legacy.json"), "w", encoding="utf-8") as handle:
            json.dump(legacy, handle, ensure_ascii=False)

        project = self.manager.get_project("legacy")

        self.assertEqual(project["chapters"][0]["content"], "正文")
        self.assertEqual(project["chapters"][0]["status"], "approved")
        self.assertEqual(project["project_profile"]["genre"], "悬疑")
        self.assertEqual(project["project_profile"]["pov"], "第三人称")
        self.assertIn("story_beats", project)
        self.assertIn("planning_sessions", project)

    def test_direction_card_selection_is_persisted(self):
        project = self.manager.create_project("测试")
        cards = [
            {"id": "direction-1-1", "title": "A"},
            {"id": "direction-1-2", "title": "B"},
        ]
        self.manager.save_direction_cards(project["id"], 1, cards)
        selected = self.manager.select_direction_card(project["id"], 1, "direction-1-2")
        self.assertEqual(selected["selected_directions"]["1"]["title"], "B")


class ApprovalLedgerTests(TemporaryDataTestCase):
    def test_approval_promotes_chapter_and_structured_state_together(self):
        project = self.manager.create_project("账本测试")
        chapter = {
            "number": 1,
            "title": "雨夜",
            "content": "阿宁在旧站遇到周启。",
            "word_count": 12,
            "summary": "阿宁遇到周启。",
            "status": "draft",
        }
        memory = {
            "type": "protagonist_status",
            "content": "阿宁位于旧站。",
            "importance": "high",
            "metadata": {"chapter": 1},
        }
        state_update = {
            "chapter_number": 1,
            "entities": [
                {"type": "character", "name": "阿宁", "state": "位于旧站"},
                {"type": "location", "name": "旧站", "state": "暴雨"},
            ],
            "relationship_changes": [
                {"source": "阿宁", "target": "周启", "type": "同盟", "description": "暂时合作"}
            ],
            "timeline_events": [
                {"time": "深夜", "location": "旧站", "characters": ["阿宁", "周启"], "event": "两人相遇"}
            ],
            "story_threads": [
                {"title": "失踪列车", "status": "open", "description": "列车去向未知"}
            ],
            "quality_scores": {
                "continuity": 90,
                "character": 84,
                "pacing": 78,
                "payoff": 75,
                "style": 88,
            },
            "quality_summary": "中段节奏仍可压缩。",
        }
        batch = self.manager.create_review_batch(
            project["id"],
            [chapter],
            {"1": {"is_consistent": True, "issues": [], "suggestions": []}},
            [memory],
            mode="single",
            state_updates={"1": state_update},
        )

        approved = self.manager.approve_review_batch(project["id"], batch["id"])

        self.assertEqual(approved["chapters"][0]["status"], "approved")
        self.assertEqual({item["name"] for item in approved["entities"]}, {"阿宁", "旧站"})
        self.assertEqual(approved["relationships"][0]["type"], "同盟")
        self.assertEqual(approved["timeline"][0]["event"], "两人相遇")
        self.assertEqual(approved["story_threads"][0]["status"], "open")
        self.assertEqual(approved["quality_reports"][0]["scores"]["continuity"], 90)
        with open(
            os.path.join(settings.MEMORIES_DIR, f"{project['id']}_memories.json"),
            encoding="utf-8",
        ) as handle:
            memories = json.load(handle)
        self.assertEqual(memories[0]["content"], "阿宁位于旧站。")


class RuleAndJsonTests(unittest.TestCase):
    def test_rules_are_scoped_enabled_and_sorted(self):
        project = {
            "rules": [
                {"name": "低优先", "scope": "writing", "priority": 10, "content": "A", "enabled": True},
                {"name": "高优先", "scope": "all", "priority": 90, "content": "B", "enabled": True},
                {"name": "关闭", "scope": "writing", "priority": 100, "content": "C", "enabled": False},
                {"name": "审校专用", "scope": "review", "priority": 80, "content": "D", "enabled": True},
            ]
        }
        compiled = RuleEngine.compile_prompt(project, "writing")
        self.assertLess(compiled.index("高优先"), compiled.index("低优先"))
        self.assertNotIn("关闭", compiled)
        self.assertNotIn("审校专用", compiled)

    def test_extract_json_accepts_markdown_fence(self):
        payload = extract_json("说明\n```json\n{\"ok\": true}\n```", dict)
        self.assertTrue(payload["ok"])


if __name__ == "__main__":
    unittest.main()
