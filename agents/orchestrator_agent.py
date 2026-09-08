import json
from typing import Dict, Any, List
from .outline_agent import OutlineAgent
from .chapter_agent import ChapterAgent
from .writing_agent import WritingAgent
from .consistency_agent import ConsistencyAgent
from .story_design_agent import StoryDesignAgent
from knowledge_base import ProjectManager, MemoryManager
from knowledge_base.rule_engine import RuleEngine

class OrchestratorAgent:
    def __init__(self):
        self.outline_agent = OutlineAgent()
        self.chapter_agent = ChapterAgent()
        self.writing_agent = WritingAgent()
        self.consistency_agent = ConsistencyAgent()
        self.story_design_agent = StoryDesignAgent()
        self.project_manager = ProjectManager()

    def _get_volume_outline(self, project: Dict[str, Any]) -> Dict[str, Any]:
        outlines = project.get("volume_outlines", [])
        if not outlines and project.get("volume_outline"):
            outlines = [project.get("volume_outline")]
        return outlines[-1] if outlines else {}

    def _get_knowledge_base(self, project: Dict[str, Any]) -> Dict[str, str]:
        return {
            "world_view": project.get("world_view", ""),
            "synopsis": project.get("synopsis", ""),
            "characters": project.get("characters", "")
        }

    def _profile_context(self, project: Dict[str, Any]) -> str:
        profile = project.get("project_profile") or {}
        return json.dumps(profile, ensure_ascii=False, indent=2) if profile else ""

    def _get_rule_context(self, project: Dict[str, Any], scope: str) -> str:
        return RuleEngine.compile_prompt(project, [scope])

    def _get_story_context(
        self,
        project: Dict[str, Any],
        chapter_num: int,
        draft_state_updates: List[Dict[str, Any]] = None,
    ) -> str:
        selected_direction = (project.get("selected_directions") or {}).get(str(chapter_num))
        beats = [
            beat for beat in (project.get("story_beats") or [])
            if (beat or {}).get("chapter_number", 0) <= chapter_num
            and (beat or {}).get("chapter_number", 0) >= max(1, chapter_num - 2)
        ]
        open_threads = [
            thread for thread in (project.get("story_threads") or [])
            if (thread or {}).get("status", "open") != "resolved"
        ][-20:]
        payload = {
            "selected_direction": selected_direction,
            "nearby_story_beats": beats,
            "open_story_threads": open_threads,
            "entity_states": (project.get("entities") or [])[-30:],
            "relationships": (project.get("relationships") or [])[-20:],
            "recent_timeline": (project.get("timeline") or [])[-12:],
            "draft_state_updates": (draft_state_updates or [])[-3:],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    def _next_chapter_number(self, project: Dict[str, Any]) -> int:
        numbers = [(c or {}).get("number", 0) for c in (project.get("chapters") or [])]
        for batch in project.get("review_batches") or []:
            if batch.get("status") not in {"approved", "force_approved"}:
                numbers.extend(batch.get("chapter_numbers") or [])
        return max(numbers or [0]) + 1

    def _chapter_summary_text(self, volume_outline: Dict[str, Any], chapter_num: int) -> str:
        for summary in volume_outline.get("chapter_summaries", []) or []:
            if summary.get("chapter_number") == chapter_num:
                return summary.get("summary", "")
        return ""

    def _chapter_title(self, volume_outline: Dict[str, Any], chapter_num: int) -> str:
        for summary in volume_outline.get("chapter_summaries", []) or []:
            if summary.get("chapter_number") == chapter_num:
                return summary.get("title", f"第{chapter_num}章")
        return f"第{chapter_num}章"

    def _combined_memories(self, memory_manager: MemoryManager, query: str, draft_memories: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        official = memory_manager.get_relevant_memories_for_text(query)
        return official + (draft_memories or [])

    def _normalize_consistency_check(self, check_result: Dict[str, Any]) -> Dict[str, Any]:
        check_result = check_result or {"is_consistent": True, "issues": [], "suggestions": []}
        normalized_issues = []
        for issue in check_result.get("issues") or []:
            if isinstance(issue, dict):
                item = dict(issue)
            else:
                item = {"description": str(issue)}
            item.setdefault("severity", "warning" if not check_result.get("is_consistent", True) else "note")
            normalized_issues.append(item)
        check_result["issues"] = normalized_issues
        return check_result

    def _has_critical_issue(self, check_result: Dict[str, Any]) -> bool:
        for issue in (check_result or {}).get("issues") or []:
            severity = str((issue or {}).get("severity", "")).lower()
            if severity in {"critical", "严重"}:
                return True
        return False

    def _batch_status(self, consistency_checks: Dict[str, Any]) -> str:
        for check in (consistency_checks or {}).values():
            if self._has_critical_issue(check):
                return "needs_revision"
        return "draft"

    def _prepare_draft_memories(self, memories: List[Dict[str, Any]], chapter_num: int) -> List[Dict[str, Any]]:
        prepared = []
        for idx, mem in enumerate(memories or [], start=1):
            metadata = dict(mem.get("metadata") or {})
            metadata.update({
                "chapter": chapter_num,
                "draft": True
            })
            prepared.append({
                "id": f"draft-{chapter_num}-{idx}",
                "type": mem.get("type", "general"),
                "content": mem.get("content", ""),
                "importance": mem.get("importance", "medium"),
                "metadata": metadata
            })
        return prepared
    
    def generate_volume_outline(self, project_id: str, theme: str) -> Dict[str, Any]:
        project = self.project_manager.get_project(project_id)
        existing_outline = project.get("volume_outline") if project else None
        knowledge_base = self._get_knowledge_base(project)
        
        outlines = project.get("volume_outlines", [])
        vol_num = len(outlines) + 1
        
        chapters = project.get("chapters", [])
        start_chapter = self._next_chapter_number(project)
        previous_chapters = chapters[-3:] if chapters else None
        
        memory_manager = MemoryManager(project_id)
        memories = memory_manager.get_all_memories()
        
        outline = self.outline_agent.generate_volume_outline(
            theme,
            existing_outline,
            knowledge_base,
            previous_chapters,
            memories,
            vol_num,
            start_chapter,
            rule_context=self._get_rule_context(project, "outline"),
            profile_context=self._profile_context(project),
        )
        
        self.project_manager.save_volume_outline(project_id, outline)
        
        return outline

    def generate_direction_cards(
        self,
        project_id: str,
        chapter_num: int = None,
        instruction: str = "",
    ) -> List[Dict[str, Any]]:
        project = self.project_manager.get_project(project_id)
        if not project:
            raise ValueError("未找到项目。")
        chapter_num = chapter_num or self._next_chapter_number(project)
        volume_outline = self._get_volume_outline(project)
        chapter_summary = self._chapter_summary_text(volume_outline, chapter_num)
        cards = self.story_design_agent.generate_direction_cards(
            chapter_num,
            chapter_summary,
            self._get_story_context(project, chapter_num),
            instruction,
            self._get_rule_context(project, "planning"),
        )
        self.project_manager.save_direction_cards(project_id, chapter_num, cards)
        return cards
    
    def generate_chapter_plan(
        self,
        project_id: str,
        chapter_num: int,
        feedback: str = None,
        previous_chapters_override: List[Dict[str, Any]] = None,
        memories_override: List[Dict[str, Any]] = None,
        planning_mode: str = "instruction",
        planning_context: str = "",
    ) -> Dict[str, Any]:
        project = self.project_manager.get_project(project_id)
        volume_outline = self._get_volume_outline(project)
        
        chapters = project.get("chapters", [])
        
        previous_chapters = previous_chapters_override
        if previous_chapters is None:
            previous_chapters = [c for c in chapters if c.get("number", 0) < chapter_num]
        
        chapter_title = self._chapter_title(volume_outline, chapter_num)
        chapter_summary_text = self._chapter_summary_text(volume_outline, chapter_num)
        knowledge_base = self._get_knowledge_base(project)
        
        memory_manager = MemoryManager(project_id)
        memories = memories_override
        if memories is None:
            memories = memory_manager.get_relevant_memories_for_text(chapter_summary_text)
        
        if planning_mode == "cards" and not planning_context:
            selected = (project.get("selected_directions") or {}).get(str(chapter_num))
            if selected:
                planning_context = json.dumps(selected, ensure_ascii=False, indent=2)

        chapter_plan = self.chapter_agent.generate_chapter_plan(
            chapter_num,
            chapter_title,
            volume_outline,
            previous_chapters,
            knowledge_base,
            feedback,
            memories,
            planning_mode=planning_mode,
            planning_context=planning_context,
            rule_context=self._get_rule_context(project, "planning"),
            story_context=self._get_story_context(project, chapter_num),
        )
        chapter_plan["planning_mode"] = planning_mode
        self.project_manager.save_chapter_outline(project_id, chapter_plan)

        story_beat = chapter_plan.get("story_beat") or {}
        if story_beat:
            beat = dict(story_beat)
            beat.update({
                "id": f"beat-chapter-{chapter_num}",
                "chapter_number": chapter_num,
                "title": chapter_plan.get("chapter_title") or f"第{chapter_num}章",
                "status": "planned",
            })
            self.project_manager.upsert_story_beat(project_id, beat)
        
        return chapter_plan

    def select_direction_and_plan(
        self,
        project_id: str,
        chapter_num: int,
        card_id: str,
        extra_instruction: str = "",
    ) -> Dict[str, Any]:
        project = self.project_manager.select_direction_card(project_id, chapter_num, card_id)
        selected = (project.get("selected_directions") or {}).get(str(chapter_num))
        planning_context = json.dumps(selected, ensure_ascii=False, indent=2)
        return self.generate_chapter_plan(
            project_id,
            chapter_num,
            feedback=extra_instruction,
            planning_mode="cards",
            planning_context=planning_context,
        )

    def discuss_chapter(
        self,
        project_id: str,
        chapter_num: int,
        message: str,
    ) -> List[Dict[str, str]]:
        project = self.project_manager.get_project(project_id)
        if not project:
            raise ValueError("未找到项目。")
        sessions = dict(project.get("planning_sessions") or {})
        history = list(sessions.get(str(chapter_num)) or [])
        reply = self.story_design_agent.discuss_chapter(
            chapter_num,
            message,
            history,
            self._get_story_context(project, chapter_num),
            self._get_rule_context(project, "planning"),
        )
        history.extend([
            {"role": "user", "content": message},
            {"role": "assistant", "content": reply},
        ])
        sessions[str(chapter_num)] = history
        self.project_manager.update_project(project_id, {"planning_sessions": sessions})
        return history

    def finalize_discussion_plan(
        self,
        project_id: str,
        chapter_num: int,
        extra_instruction: str = "",
    ) -> Dict[str, Any]:
        project = self.project_manager.get_project(project_id)
        history = (project.get("planning_sessions") or {}).get(str(chapter_num), [])
        if not history:
            raise ValueError("当前章节还没有共创对话。")
        transcript = "\n".join(
            f"{item.get('role', 'user')}：{item.get('content', '')}"
            for item in history
        )
        return self.generate_chapter_plan(
            project_id,
            chapter_num,
            feedback=extra_instruction,
            planning_mode="dialog",
            planning_context=transcript,
        )

    def clear_planning_session(self, project_id: str, chapter_num: int) -> Dict[str, Any]:
        project = self.project_manager.get_project(project_id)
        sessions = dict(project.get("planning_sessions") or {})
        sessions.pop(str(chapter_num), None)
        return self.project_manager.update_project(project_id, {"planning_sessions": sessions})
    
    def _write_chapter_draft(
        self,
        project_id: str,
        chapter_plan: Dict[str, Any] = None,
        target_chapter_num: int = None,
        feedback: str = None,
        previous_chapters_override: List[Dict[str, Any]] = None,
        draft_memories: List[Dict[str, Any]] = None,
        draft_state_updates: List[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        project = self.project_manager.get_project(project_id)
        volume_outline = self._get_volume_outline(project)
        chapters = project.get("chapters", [])
        memory_manager = MemoryManager(project_id)
        
        if not chapter_plan:
            chapter_num = target_chapter_num if target_chapter_num is not None else self._next_chapter_number(project)
            chapter_summary_text = self._chapter_summary_text(volume_outline, chapter_num)
            memories = self._combined_memories(memory_manager, chapter_summary_text, draft_memories)
            chapter_plan = self.generate_chapter_plan(
                project_id,
                chapter_num,
                feedback=feedback,
                previous_chapters_override=previous_chapters_override,
                memories_override=memories
            )
            project = self.project_manager.get_project(project_id)
            # 用新生成的详细章节计划重新匹配过滤记忆，供后续撰写正文使用
            plan_text = f"{chapter_plan.get('chapter_objective', '')} {chapter_plan.get('main_scenes', '')} {chapter_plan.get('key_events', '')}"
            memories = self._combined_memories(memory_manager, plan_text, draft_memories)
        else:
            chapter_num = chapter_plan.get("chapter_number", len(chapters) + 1)
            # 使用章节计划中的详细内容来精准匹配记忆
            plan_text = f"{chapter_plan.get('chapter_objective', '')} {chapter_plan.get('main_scenes', '')} {chapter_plan.get('key_events', '')}"
            memories = self._combined_memories(memory_manager, plan_text, draft_memories)
            
        knowledge_base = self._get_knowledge_base(project)
        
        previous_chapters = previous_chapters_override
        if previous_chapters is None:
            previous_chapters = [c for c in chapters if c.get("number", 0) < chapter_num]

        story_context = self._get_story_context(project, chapter_num, draft_state_updates)
        writing_rules = self._get_rule_context(project, "writing")
        chapter = self.writing_agent.write_chapter(
            chapter_plan,
            volume_outline,
            previous_chapters,
            memories,
            knowledge_base,
            feedback,
            rule_context=writing_rules,
            story_context=story_context,
        )

        state_update = self.consistency_agent.analyze_chapter_state(
            chapter.get("content", ""),
            chapter_num,
            story_context,
        )
        summary = state_update.get("summary") or self.consistency_agent.summarize_chapter(
            chapter.get("content", "")
        )
        
        chapter_data = {
            "number": chapter_plan.get("chapter_number"),
            "title": chapter_plan.get("chapter_title"),
            "content": chapter.get("content"),
            "word_count": chapter.get("word_count"),
            "summary": summary,
            "status": "draft"
        }

        check_result = self.consistency_agent.check_consistency(
            chapter_data["content"],
            volume_outline,
            previous_chapters,
            memories,
            rule_context=self._get_rule_context(project, "review"),
            story_context=story_context,
        )
        check_result = self._normalize_consistency_check(check_result)

        if check_result.get("quality_scores"):
            state_update["quality_scores"] = check_result["quality_scores"]
        new_memories = state_update.get("memories") or []
        prepared_memories = self._prepare_draft_memories(new_memories, chapter_data["number"])
        
        return {
            "chapter": chapter_data,
            "consistency_check": check_result,
            "new_memories": prepared_memories,
            "state_update": state_update,
        }

    def write_chapter(self, project_id: str, chapter_plan: Dict[str, Any] = None, target_chapter_num: int = None, feedback: str = None) -> Dict[str, Any]:
        project = self.project_manager.get_project(project_id)
        chapter_num = target_chapter_num if target_chapter_num is not None else self._next_chapter_number(project)
        previous_chapters = [c for c in (project.get("chapters") or []) if c.get("number", 0) < chapter_num]
        result = self._write_chapter_draft(
            project_id,
            chapter_plan=chapter_plan,
            target_chapter_num=chapter_num,
            feedback=feedback,
            previous_chapters_override=previous_chapters,
            draft_memories=[]
        )
        checks = {str(result["chapter"]["number"]): result["consistency_check"]}
        batch = self.project_manager.create_review_batch(
            project_id,
            [result["chapter"]],
            checks,
            result["new_memories"],
            mode="single",
            status=self._batch_status(checks),
            state_updates={str(result["chapter"]["number"]): result["state_update"]},
        )
        result["batch"] = batch
        return result
    
    def write_three_chapters(self, project_id: str, start_chapter: int = None) -> Dict[str, Any]:
        project = self.project_manager.get_project(project_id)
        approved_chapters = project.get("chapters", [])
        
        if start_chapter is None:
            start_chapter = self._next_chapter_number(project)
        
        results = []
        draft_chapters = []
        draft_memories = []
        draft_state_updates = []
        consistency_checks = {}

        for i in range(3):
            chapter_num = start_chapter + i
            previous_chapters = [
                c for c in approved_chapters + draft_chapters
                if (c or {}).get("number", 0) < chapter_num
            ]
            result = self._write_chapter_draft(
                project_id,
                target_chapter_num=chapter_num,
                previous_chapters_override=previous_chapters,
                draft_memories=draft_memories,
                draft_state_updates=draft_state_updates,
            )
            results.append(result)
            draft_chapters.append(result["chapter"])
            draft_memories.extend(result["new_memories"])
            draft_state_updates.append(result["state_update"])
            consistency_checks[str(chapter_num)] = result["consistency_check"]
        
        batch = self.project_manager.create_review_batch(
            project_id,
            draft_chapters,
            consistency_checks,
            draft_memories,
            mode="three",
            status=self._batch_status(consistency_checks),
            state_updates={
                str(item.get("chapter_number")): item
                for item in draft_state_updates
            },
        )

        return {
            "batch": batch,
            "results": results
        }

    def rewrite_batch_chapter(self, project_id: str, batch_id: str, chapter_num: int, feedback: str = None) -> Dict[str, Any]:
        project = self.project_manager.get_project(project_id)
        batch = self.project_manager.get_review_batch(project_id, batch_id)
        if not batch:
            raise ValueError("未找到待审批次。")

        old_chapter = None
        for chapter in batch.get("chapters") or []:
            if (chapter or {}).get("number") == chapter_num:
                old_chapter = chapter
                break
        if not old_chapter:
            raise ValueError("未找到要重写的草稿章节。")

        batch_chapters = batch.get("chapters") or []
        prior_batch_chapters = [
            c for c in batch_chapters
            if (c or {}).get("number", 0) < chapter_num
        ]
        previous_chapters = [
            c for c in (project.get("chapters") or []) + prior_batch_chapters
            if (c or {}).get("number", 0) < chapter_num
        ]
        usable_draft_memories = [
            m for m in (batch.get("draft_memories") or [])
            if (m.get("metadata") or {}).get("chapter", 0) < chapter_num
        ]
        usable_state_updates = [
            update for key, update in (batch.get("state_updates") or {}).items()
            if str(key).isdigit() and int(key) < chapter_num
        ]

        result = self._write_chapter_draft(
            project_id,
            target_chapter_num=chapter_num,
            feedback=feedback,
            previous_chapters_override=previous_chapters,
            draft_memories=usable_draft_memories,
            draft_state_updates=usable_state_updates,
        )

        new_chapters = []
        for chapter in batch_chapters:
            if (chapter or {}).get("number") == chapter_num:
                new_chapters.append(result["chapter"])
            else:
                new_chapters.append(chapter)

        new_draft_memories = [
            m for m in (batch.get("draft_memories") or [])
            if (m.get("metadata") or {}).get("chapter") != chapter_num
        ] + result["new_memories"]

        checks = dict(batch.get("consistency_checks") or {})
        checks[str(chapter_num)] = result["consistency_check"]
        state_updates = dict(batch.get("state_updates") or {})
        state_updates[str(chapter_num)] = result["state_update"]

        history = batch.get("draft_history") or []
        history.append({
            "chapter_number": chapter_num,
            "chapter": old_chapter,
            "consistency_check": (batch.get("consistency_checks") or {}).get(str(chapter_num)),
            "draft_memories": [
                m for m in (batch.get("draft_memories") or [])
                if (m.get("metadata") or {}).get("chapter") == chapter_num
            ],
            "state_update": (batch.get("state_updates") or {}).get(str(chapter_num)),
            "feedback": feedback,
        })

        feedback_history = batch.get("feedback_history") or []
        feedback_history.append({
            "chapter_number": chapter_num,
            "feedback": feedback,
        })

        updated_batch = self.project_manager.update_review_batch(project_id, batch_id, {
            "chapters": new_chapters,
            "consistency_checks": checks,
            "draft_memories": new_draft_memories,
            "state_updates": state_updates,
            "draft_history": history,
            "feedback_history": feedback_history,
            "status": self._batch_status(checks)
        })

        result["batch"] = updated_batch
        return result

    def approve_review_batch(self, project_id: str, batch_id: str, feedback: str = "", suggestions: List[str] = None, force: bool = False) -> Dict[str, Any]:
        batch = self.project_manager.get_review_batch(project_id, batch_id)
        if not batch:
            raise ValueError("未找到待审批次。")
        if batch.get("status") == "needs_revision" and not force:
            raise ValueError("该批次仍有严重问题，请先重写相关单章，或使用强制通过。")
        return self.project_manager.approve_review_batch(project_id, batch_id, feedback, suggestions or [], force)

    def delete_review_batch(self, project_id: str, batch_id: str) -> Dict[str, Any]:
        batch = self.project_manager.get_review_batch(project_id, batch_id)
        if not batch:
            raise ValueError("未找到待审批次。")
        if batch.get("status") in {"approved", "force_approved"}:
            raise ValueError("已审核通过的批次不能删除。")
        return self.project_manager.delete_review_batch(project_id, batch_id)
