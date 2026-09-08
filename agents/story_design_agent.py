from typing import Any, Dict, List

from utils.json_utils import extract_json
from utils.llm_factory import LLMFactory


class StoryDesignAgent:
    """Explore alternative chapter directions before committing to a plan."""

    def __init__(self):
        self.llm = LLMFactory()

    def generate_direction_cards(
        self,
        chapter_num: int,
        chapter_summary: str,
        story_context: str,
        instruction: str = "",
        rule_context: str = "",
    ) -> List[Dict[str, Any]]:
        system_prompt = """你是长篇小说的剧情决策编辑。请为同一章提出三个真正不同、但都遵守既定设定的发展方向。
每个方向必须能承接前文，并写清冲突、转折、代价、收束与后续钩子。不要只替换人物或场景名称。
只输出 JSON 数组。每项字段为：title、premise、conflict、turn、payoff、hook、risks、characters、locations、foreshadowing。"""
        prompt = f"""章节：第{chapter_num}章
既定章节梗概：{chapter_summary or '暂无，允许基于上下文设计'}
用户偏好：{instruction or '无额外要求'}

{story_context}

{rule_context}

请输出恰好三个方向卡。"""
        response = self.llm.call_reasoning(prompt, system_prompt)
        try:
            cards = extract_json(response, list)
        except (ValueError, TypeError):
            cards = []

        normalized = []
        for index, card in enumerate(cards[:3], start=1):
            if not isinstance(card, dict):
                continue
            item = dict(card)
            item["id"] = f"direction-{chapter_num}-{index}"
            item["chapter_number"] = chapter_num
            item.setdefault("title", f"方向 {index}")
            item.setdefault("premise", "")
            item.setdefault("conflict", "")
            item.setdefault("turn", "")
            item.setdefault("payoff", "")
            item.setdefault("hook", "")
            item.setdefault("risks", [])
            item.setdefault("characters", [])
            item.setdefault("locations", [])
            item.setdefault("foreshadowing", [])
            normalized.append(item)

        if len(normalized) == 3:
            return normalized

        fallback_titles = ["稳步推进", "关系反转", "代价升级"]
        return [
            {
                "id": f"direction-{chapter_num}-{index}",
                "chapter_number": chapter_num,
                "title": title,
                "premise": chapter_summary or "承接前文并推进当前目标。",
                "conflict": "围绕当前目标制造可解决但有代价的阻力。",
                "turn": "揭示一条会改变人物判断的新信息。",
                "payoff": "完成本章阶段目标，并让人物状态发生可追踪变化。",
                "hook": "留下明确、可在后文兑现的问题。",
                "risks": ["需要人工确认与既有设定是否重复"],
                "characters": [],
                "locations": [],
                "foreshadowing": [],
            }
            for index, title in enumerate(fallback_titles, start=1)
        ]

    def discuss_chapter(
        self,
        chapter_num: int,
        message: str,
        history: List[Dict[str, str]],
        story_context: str,
        rule_context: str = "",
    ) -> str:
        system_prompt = """你是小说剧情顾问，不直接代写正文。你的任务是帮助作者把模糊想法变成可执行的章节决策。
先指出想法对人物动机、因果、节奏和后续回收的影响，再给出2-3个具体选择；若存在关键空缺，最后只问一个最重要的问题。回答要精炼。"""
        recent = history[-8:]
        history_text = "\n".join(
            f"{item.get('role', 'user')}：{item.get('content', '')}"
            for item in recent
        )
        prompt = f"""目标章节：第{chapter_num}章
已有讨论：
{history_text or '暂无'}

作者新消息：{message}

结构化故事状态：
{story_context}

{rule_context}"""
        return self.llm.call_reasoning(prompt, system_prompt).strip()
