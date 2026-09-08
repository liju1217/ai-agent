import os
import json
import uuid
from copy import deepcopy
from datetime import datetime
from typing import Dict, Any, List, Optional
from config import settings

class ProjectManager:
    PROJECT_DEFAULTS = {
        "volume_outlines": [],
        "chapter_outlines": [],
        "chapters": [],
        "review_batches": [],
        "reviews": [],
        "memories": [],
        "project_profile": {
            "genre": "",
            "tone": "",
            "pov": "第三人称",
            "target_words": 0,
            "theme": "",
            "creative_direction": "",
        },
        "rules": [],
        "direction_cards": {},
        "selected_directions": {},
        "planning_sessions": {},
        "story_beats": [],
        "story_threads": [],
        "entities": [],
        "relationships": [],
        "timeline": [],
        "quality_reports": [],
        "workflow": {"stage": "foundation", "next_action": "完善创作设定"},
    }

    def __init__(self):
        self.projects_dir = settings.PROJECTS_DIR
        self.exports_dir = os.path.join(settings.DATA_DIR, "exports")
        os.makedirs(self.projects_dir, exist_ok=True)
        os.makedirs(self.exports_dir, exist_ok=True)

    def _now(self) -> str:
        return datetime.now().isoformat()

    def _project_path(self, project_id: str) -> str:
        return os.path.join(self.projects_dir, f"{project_id}.json")

    def _write_project(self, project: Dict[str, Any]) -> Dict[str, Any]:
        project_path = self._project_path(project["id"])
        with open(project_path, "w", encoding="utf-8") as f:
            json.dump(project, f, ensure_ascii=False, indent=2)
        return project

    def _normalize_project(self, project: Dict[str, Any]) -> tuple[Dict[str, Any], bool]:
        changed = False

        if "volume_outlines" not in project:
            old_outline = project.get("volume_outline")
            project["volume_outlines"] = [old_outline] if old_outline else []
            changed = True

        for key, default in self.PROJECT_DEFAULTS.items():
            if key not in project:
                project[key] = deepcopy(default)
                changed = True

        for nested_key in ("project_profile", "workflow"):
            default = self.PROJECT_DEFAULTS[nested_key]
            current = project.get(nested_key) or {}
            merged = deepcopy(default)
            merged.update(current)
            if merged != current:
                project[nested_key] = merged
                changed = True

        for batch in project.get("review_batches") or []:
            if "state_updates" not in batch:
                batch["state_updates"] = {}
                changed = True

        workflow = project.get("workflow") or {}
        waiting_review = any(
            (batch or {}).get("status") not in {"approved", "force_approved"}
            for batch in (project.get("review_batches") or [])
        )
        if waiting_review and workflow.get("stage") != "review":
            project["workflow"] = {"stage": "review", "next_action": "审核并确认草稿"}
            changed = True
        elif not waiting_review and project.get("chapters") and workflow.get("stage") in {"foundation", "review"}:
            next_chapter = max(
                [(chapter or {}).get("number", 0) for chapter in (project.get("chapters") or [])] or [0]
            ) + 1
            project["workflow"] = {"stage": "planning", "next_action": f"规划第{next_chapter}章"}
            changed = True
        elif (
            not waiting_review
            and project.get("volume_outlines")
            and workflow.get("stage") == "foundation"
        ):
            project["workflow"] = {"stage": "planning", "next_action": "规划下一章"}
            changed = True

        for chapter in project.get("chapters") or []:
            if chapter and chapter.get("status") != "approved":
                chapter["status"] = "approved"
                changed = True

        return project, changed

    def _export_chapter(self, project: Dict[str, Any], chapter: Dict[str, Any]):
        project_export_dir = os.path.join(
            self.exports_dir,
            project["name"].replace("/", "_").replace("\\", "_")
        )
        os.makedirs(project_export_dir, exist_ok=True)
        safe_title = str(chapter.get('title', '未命名')).replace("/", "_").replace("\\", "_")
        txt_path = os.path.join(project_export_dir, f"第{chapter.get('number', 0):03d}章_{safe_title}.txt")
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(f"第{chapter.get('number', 0)}章 {chapter.get('title', '')}\n\n")
            f.write(chapter.get("content", ""))

    def _next_review_batch_id(self, project: Dict[str, Any]) -> str:
        existing = project.get("review_batches") or []
        max_num = 0
        for batch in existing:
            batch_id = str((batch or {}).get("id", ""))
            if not batch_id.startswith("batch-"):
                continue
            try:
                max_num = max(max_num, int(batch_id.rsplit("-", 1)[-1]))
            except ValueError:
                continue
        return f"batch-{max_num + 1:04d}"
    
    def create_project(
        self,
        name: str,
        description: str = "",
        profile: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        project_id = str(uuid.uuid4())
        now = self._now()
        project = {
            "id": project_id,
            "name": name,
            "description": description,
            "created_at": now,
            "updated_at": now,
            "status": "draft",
            "volume_outline": None,
            **deepcopy(self.PROJECT_DEFAULTS),
        }
        if profile:
            project["project_profile"].update(profile)
        
        return self._write_project(project)
    
    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        project_path = self._project_path(project_id)
        if os.path.exists(project_path):
            with open(project_path, "r", encoding="utf-8") as f:
                project = json.load(f)
            project, changed = self._normalize_project(project)
            if changed:
                self._write_project(project)
            return project
        return None
    
    def list_projects(self) -> List[Dict[str, Any]]:
        projects = []
        for filename in os.listdir(self.projects_dir):
            if filename.endswith(".json"):
                project_id = filename[:-5]
                project = self.get_project(project_id)
                if project:
                    projects.append(project)
        return sorted(projects, key=lambda x: x["updated_at"], reverse=True)
    
    def update_project(self, project_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if project:
            project.update(updates)
            project["updated_at"] = self._now()
            return self._write_project(project)
        return None
    
    def save_volume_outline(self, project_id: str, outline: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None
            
        outlines = project.get("volume_outlines") or []
        outlines.append(outline)
        workflow = dict(project.get("workflow") or {})
        workflow.update({"stage": "planning", "next_action": "规划下一章"})
        project = self.update_project(project_id, {
            "volume_outlines": outlines,
            "workflow": workflow,
        })
        
        if project:
            project_export_dir = __import__('os').path.join(self.exports_dir, project["name"].replace("/", "_").replace("\\", "_"))
            __import__('os').makedirs(project_export_dir, exist_ok=True)
            vol_index = len(outlines)
            txt_path = __import__('os').path.join(project_export_dir, f"{vol_index:02d}_分卷大纲.txt")
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(f"卷名：{outline.get('volume_name') or ''}\n")
                f.write(f"核心冲突：{outline.get('core_conflict') or ''}\n\n")
                structure = outline.get("structure") or {}
                f.write("【结构】\n")
                f.write(f"开端：{structure.get('beginning') or ''}\n")
                f.write(f"发展：{structure.get('development') or ''}\n")
                f.write(f"高潮：{structure.get('climax') or ''}\n")
                f.write(f"悬念：{structure.get('ending_suspense') or ''}\n\n")
                f.write("【章节梗概】\n")
                for summary in (outline.get("chapter_summaries") or []):
                    summary = summary or {}
                    f.write(f"第{summary.get('chapter_number', '')}章 {summary.get('title') or ''}\n")
                    f.write(f"{summary.get('summary') or ''}\n\n")
        return project
    
    def delete_volume_outline(self, project_id: str, index: int = -1) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if project and project.get("volume_outlines"):
            outlines = project["volume_outlines"]
            if 0 <= index < len(outlines) or (index == -1 and outlines):
                if index == -1:
                    outlines.pop()
                else:
                    outlines.pop(index)
                return self.update_project(project_id, {"volume_outlines": outlines})
        return None
    
    def save_chapter_outline(self, project_id: str, chapter_outline: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if project:
            chapter_outlines = project.get("chapter_outlines") or []
            chapter_number = chapter_outline.get("chapter_number")
            replaced = False
            for index, existing in enumerate(chapter_outlines):
                if chapter_number is not None and (existing or {}).get("chapter_number") == chapter_number:
                    chapter_outlines[index] = chapter_outline
                    replaced = True
                    break
            if not replaced:
                chapter_outlines.append(chapter_outline)
            workflow = dict(project.get("workflow") or {})
            workflow.update({"stage": "drafting", "next_action": f"撰写第{chapter_number or '?'}章"})
            return self.update_project(project_id, {
                "chapter_outlines": chapter_outlines,
                "workflow": workflow,
            })
        return None

    def save_direction_cards(
        self,
        project_id: str,
        chapter_num: int,
        cards: List[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None
        direction_cards = dict(project.get("direction_cards") or {})
        direction_cards[str(chapter_num)] = cards
        return self.update_project(project_id, {"direction_cards": direction_cards})

    def select_direction_card(
        self,
        project_id: str,
        chapter_num: int,
        card_id: str,
    ) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None
        cards = (project.get("direction_cards") or {}).get(str(chapter_num), [])
        selected = next((card for card in cards if card.get("id") == card_id), None)
        if not selected:
            raise ValueError("未找到要选择的剧情方向卡。")
        selected_directions = dict(project.get("selected_directions") or {})
        selected_directions[str(chapter_num)] = selected
        return self.update_project(project_id, {"selected_directions": selected_directions})

    def upsert_rule(self, project_id: str, rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None
        item = dict(rule)
        item.setdefault("id", f"rule-{uuid.uuid4().hex[:10]}")
        item.setdefault("scope", "all")
        item.setdefault("priority", 50)
        item.setdefault("enabled", True)
        item.setdefault("created_at", self._now())
        item["updated_at"] = self._now()

        rules = project.get("rules") or []
        for index, existing in enumerate(rules):
            if (existing or {}).get("id") == item["id"]:
                merged = dict(existing)
                merged.update(item)
                rules[index] = merged
                break
        else:
            rules.append(item)
        return self.update_project(project_id, {"rules": rules})

    def set_rule_enabled(self, project_id: str, rule_id: str, enabled: bool) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None
        rules = project.get("rules") or []
        for rule in rules:
            if (rule or {}).get("id") == rule_id:
                rule["enabled"] = bool(enabled)
                rule["updated_at"] = self._now()
                break
        return self.update_project(project_id, {"rules": rules})

    def delete_rule(self, project_id: str, rule_id: str) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None
        rules = [rule for rule in (project.get("rules") or []) if (rule or {}).get("id") != rule_id]
        return self.update_project(project_id, {"rules": rules})

    def upsert_story_beat(self, project_id: str, beat: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None
        item = dict(beat)
        item.setdefault("id", f"beat-{uuid.uuid4().hex[:10]}")
        item.setdefault("status", "planned")
        item["updated_at"] = self._now()
        beats = project.get("story_beats") or []
        for index, existing in enumerate(beats):
            if (existing or {}).get("id") == item["id"]:
                merged = dict(existing)
                merged.update(item)
                beats[index] = merged
                break
        else:
            beats.append(item)
        beats.sort(key=lambda value: ((value or {}).get("chapter_number", 0), (value or {}).get("id", "")))
        return self.update_project(project_id, {"story_beats": beats})
    
    def save_chapter(self, project_id: str, chapter: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if project:
            chapters = project.get("chapters") or []
            existing_idx = -1
            for i, c in enumerate(chapters):
                if (c or {}).get("number") == chapter.get("number"):
                    existing_idx = i
                    break
            
            if existing_idx != -1:
                chapters[existing_idx] = chapter
            else:
                chapters.append(chapter)
                
            chapters = sorted(chapters, key=lambda c: (c or {}).get("number", 0))
            updated_project = self.update_project(project_id, {"chapters": chapters})
            if updated_project and chapter.get("status", "approved") == "approved":
                self._export_chapter(updated_project, chapter)
                
            return updated_project
        return None

    def create_review_batch(
        self,
        project_id: str,
        chapters: List[Dict[str, Any]],
        consistency_checks: Dict[str, Any],
        draft_memories: List[Dict[str, Any]],
        mode: str,
        status: str = "draft",
        state_updates: Dict[str, Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None

        now = self._now()
        chapter_numbers = [(c or {}).get("number") for c in chapters if c]
        batch = {
            "id": self._next_review_batch_id(project),
            "mode": mode,
            "status": status,
            "chapter_start": min(chapter_numbers) if chapter_numbers else None,
            "chapter_end": max(chapter_numbers) if chapter_numbers else None,
            "chapter_numbers": chapter_numbers,
            "chapters": chapters,
            "consistency_checks": consistency_checks,
            "draft_memories": draft_memories,
            "state_updates": state_updates or {},
            "draft_history": [],
            "feedback_history": [],
            "created_at": now,
            "updated_at": now
        }

        batches = project.get("review_batches") or []
        batches.append(batch)
        workflow = dict(project.get("workflow") or {})
        workflow.update({"stage": "review", "next_action": "审核并确认草稿"})
        self.update_project(project_id, {
            "review_batches": batches,
            "workflow": workflow,
        })
        return batch

    def update_review_batch(self, project_id: str, batch_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None

        batches = project.get("review_batches") or []
        for batch in batches:
            if batch.get("id") == batch_id:
                batch.update(updates)
                batch["updated_at"] = self._now()
                self.update_project(project_id, {"review_batches": batches})
                return batch
        return None

    def get_review_batch(self, project_id: str, batch_id: str) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None
        for batch in project.get("review_batches") or []:
            if batch.get("id") == batch_id:
                return batch
        return None

    def delete_review_batch(self, project_id: str, batch_id: str) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None

        batches = project.get("review_batches") or []
        target = None
        remaining_batches = []
        for batch in batches:
            if (batch or {}).get("id") == batch_id:
                target = batch
            else:
                remaining_batches.append(batch)

        if not target:
            return project
        if target.get("status") in {"approved", "force_approved"}:
            raise ValueError("已审核通过的批次不能删除。")

        return self.update_project(project_id, {"review_batches": remaining_batches})

    def _apply_state_updates(
        self,
        project: Dict[str, Any],
        state_updates: Dict[str, Dict[str, Any]],
    ) -> None:
        """Promote approved draft observations into the project's continuity ledger."""
        entities = project.get("entities") or []
        relationships = project.get("relationships") or []
        timeline = project.get("timeline") or []
        story_threads = project.get("story_threads") or []
        quality_reports = project.get("quality_reports") or []

        def chapter_order(item):
            try:
                return int(item[0])
            except (TypeError, ValueError):
                return 0

        for chapter_key, update in sorted((state_updates or {}).items(), key=chapter_order):
            if not isinstance(update, dict):
                continue
            try:
                chapter_num = int(update.get("chapter_number") or chapter_key)
            except (TypeError, ValueError):
                chapter_num = 0

            for raw_entity in update.get("entities") or []:
                if not isinstance(raw_entity, dict):
                    continue
                entity = dict(raw_entity)
                entity_type = entity.get("type") or entity.get("entity_type") or "other"
                name = str(entity.get("name") or "").strip()
                if not name:
                    continue
                current_state = entity.get("state") or entity.get("current_state") or ""
                match = next(
                    (
                        existing for existing in entities
                        if str((existing or {}).get("name", "")).casefold() == name.casefold()
                        and (existing or {}).get("type", "other") == entity_type
                    ),
                    None,
                )
                history_item = {
                    "chapter_number": chapter_num,
                    "state": current_state,
                    "description": entity.get("description") or "",
                }
                if match:
                    for key, value in entity.items():
                        if value not in (None, "", []):
                            match[key] = value
                    match["type"] = entity_type
                    match["last_chapter"] = chapter_num
                    history = match.get("history") or []
                    history.append(history_item)
                    match["history"] = history
                else:
                    entity.update({
                        "id": entity.get("id") or f"entity-{uuid.uuid4().hex[:10]}",
                        "type": entity_type,
                        "name": name,
                        "state": current_state,
                        "first_chapter": chapter_num,
                        "last_chapter": chapter_num,
                        "history": [history_item],
                    })
                    entities.append(entity)

            for raw_relationship in update.get("relationship_changes") or []:
                if not isinstance(raw_relationship, dict):
                    continue
                relationship = dict(raw_relationship)
                source = str(
                    relationship.get("source")
                    or relationship.get("character_a")
                    or relationship.get("from")
                    or ""
                ).strip()
                target = str(
                    relationship.get("target")
                    or relationship.get("character_b")
                    or relationship.get("to")
                    or ""
                ).strip()
                if not source or not target:
                    continue
                relation_type = relationship.get("type") or "relationship"
                match = next(
                    (
                        existing for existing in relationships
                        if {
                            str((existing or {}).get("source", "")).casefold(),
                            str((existing or {}).get("target", "")).casefold(),
                        } == {source.casefold(), target.casefold()}
                        and (existing or {}).get("type", "relationship") == relation_type
                    ),
                    None,
                )
                history_item = {
                    "chapter_number": chapter_num,
                    "description": relationship.get("description") or relationship.get("change") or "",
                }
                if match:
                    match.update({
                        key: value for key, value in relationship.items()
                        if value not in (None, "", [])
                    })
                    match["last_chapter"] = chapter_num
                    history = match.get("history") or []
                    history.append(history_item)
                    match["history"] = history
                else:
                    relationship.update({
                        "id": relationship.get("id") or f"relationship-{uuid.uuid4().hex[:10]}",
                        "source": source,
                        "target": target,
                        "type": relation_type,
                        "first_chapter": chapter_num,
                        "last_chapter": chapter_num,
                        "history": [history_item],
                    })
                    relationships.append(relationship)

            for raw_event in update.get("timeline_events") or []:
                if not isinstance(raw_event, dict):
                    continue
                event = dict(raw_event)
                event["chapter_number"] = chapter_num
                event.setdefault("id", f"event-{uuid.uuid4().hex[:10]}")
                event_text = event.get("event") or event.get("description") or ""
                signature = (
                    chapter_num,
                    str(event.get("time") or event.get("time_label") or ""),
                    str(event.get("location") or ""),
                    str(event_text),
                )
                exists = any(
                    (
                        (existing or {}).get("chapter_number"),
                        str((existing or {}).get("time") or (existing or {}).get("time_label") or ""),
                        str((existing or {}).get("location") or ""),
                        str((existing or {}).get("event") or (existing or {}).get("description") or ""),
                    ) == signature
                    for existing in timeline
                )
                if not exists:
                    timeline.append(event)

            for raw_thread in update.get("story_threads") or []:
                thread = {"title": raw_thread} if isinstance(raw_thread, str) else dict(raw_thread or {})
                title = str(thread.get("title") or thread.get("name") or "").strip()
                if not title:
                    continue
                match = next(
                    (item for item in story_threads if str((item or {}).get("title", "")).casefold() == title.casefold()),
                    None,
                )
                if match:
                    match.update({key: value for key, value in thread.items() if value not in (None, "", [])})
                    match["last_chapter"] = chapter_num
                else:
                    thread.update({
                        "id": thread.get("id") or f"thread-{uuid.uuid4().hex[:10]}",
                        "title": title,
                        "status": thread.get("status") or "open",
                        "first_chapter": chapter_num,
                        "last_chapter": chapter_num,
                    })
                    story_threads.append(thread)

            scores = update.get("quality_scores") or {}
            if scores:
                report = {
                    "chapter_number": chapter_num,
                    "scores": scores,
                    "summary": update.get("quality_summary") or "",
                    "created_at": self._now(),
                }
                quality_reports = [
                    item for item in quality_reports
                    if (item or {}).get("chapter_number") != chapter_num
                ]
                quality_reports.append(report)

        timeline.sort(key=lambda item: (
            (item or {}).get("chapter_number", 0),
            str((item or {}).get("time") or ""),
        ))
        quality_reports.sort(key=lambda item: (item or {}).get("chapter_number", 0))
        project.update({
            "entities": entities,
            "relationships": relationships,
            "timeline": timeline,
            "story_threads": story_threads,
            "quality_reports": quality_reports,
        })

    def approve_review_batch(
        self,
        project_id: str,
        batch_id: str,
        feedback: str = "",
        suggestions: List[str] = None,
        force: bool = False
    ) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if not project:
            return None

        batches = project.get("review_batches") or []
        batch = None
        for item in batches:
            if item.get("id") == batch_id:
                batch = item
                break
        if not batch or batch.get("status") in {"approved", "force_approved"}:
            return project

        now = self._now()
        chapters = project.get("chapters") or []
        for draft in batch.get("chapters") or []:
            approved = dict(draft)
            approved["status"] = "approved"
            approved["approved_at"] = now
            approved["review_batch_id"] = batch_id

            existing_idx = -1
            for i, chapter in enumerate(chapters):
                if (chapter or {}).get("number") == approved.get("number"):
                    existing_idx = i
                    break
            if existing_idx != -1:
                chapters[existing_idx] = approved
            else:
                chapters.append(approved)

        chapters = sorted(chapters, key=lambda c: (c or {}).get("number", 0))

        batch["status"] = "force_approved" if force else "approved"
        batch["approved_at"] = now
        batch["forced_approval"] = force
        batch["review_feedback"] = feedback
        batch["review_suggestions"] = suggestions or []
        batch["updated_at"] = now

        review = {
            "batch_id": batch_id,
            "chapter_start": batch.get("chapter_start"),
            "chapter_end": batch.get("chapter_end"),
            "feedback": feedback,
            "suggestions": suggestions or [],
            "forced_approval": force,
            "created_at": now
        }
        reviews = project.get("reviews") or []
        reviews.append(review)

        self._apply_state_updates(project, batch.get("state_updates") or {})
        workflow = dict(project.get("workflow") or {})
        next_chapter = max([chapter.get("number", 0) for chapter in chapters] or [0]) + 1
        workflow.update({"stage": "planning", "next_action": f"规划第{next_chapter}章"})

        project.update({
            "chapters": chapters,
            "review_batches": batches,
            "reviews": reviews,
            "workflow": workflow,
            "updated_at": now
        })
        self._write_project(project)

        for chapter in batch.get("chapters") or []:
            approved_chapter = dict(chapter)
            approved_chapter["status"] = "approved"
            self._export_chapter(project, approved_chapter)

        from .memory_manager import MemoryManager
        memory_manager = MemoryManager(project_id)
        for mem in batch.get("draft_memories") or []:
            metadata = dict(mem.get("metadata") or {})
            metadata.update({
                "source": "review_batch",
                "batch_id": batch_id,
                "importance": mem.get("importance", metadata.get("importance", "medium"))
            })
            memory_manager.add_memory(
                mem.get("type", "general"),
                mem.get("content", ""),
                metadata
            )

        return project
    
    def delete_chapter(self, project_id: str, chapter_num: int) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if project:
            chapters = project.get("chapters", [])
            new_chapters = [c for c in chapters if c.get("number") != chapter_num]
            if len(new_chapters) != len(chapters):
                return self.update_project(project_id, {"chapters": new_chapters})
            return project
        return None
    
    def add_review(self, project_id: str, review: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if project:
            reviews = project.get("reviews", [])
            review["created_at"] = datetime.now().isoformat()
            reviews.append(review)
            return self.update_project(project_id, {"reviews": reviews})
        return None
    
    def add_memory(self, project_id: str, memory: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        project = self.get_project(project_id)
        if project:
            memories = project.get("memories", [])
            memory["created_at"] = datetime.now().isoformat()
            memories.append(memory)
            return self.update_project(project_id, {"memories": memories})
        return None
