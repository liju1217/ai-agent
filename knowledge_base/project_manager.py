import os
import json
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from config import settings

class ProjectManager:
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

        if "review_batches" not in project:
            project["review_batches"] = []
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
        return f"batch-{len(existing) + 1:04d}"
    
    def create_project(self, name: str, description: str = "") -> Dict[str, Any]:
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
            "volume_outlines": [],
            "chapter_outlines": [],
            "chapters": [],
            "review_batches": [],
            "reviews": [],
            "memories": []
        }
        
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
        project = self.update_project(project_id, {"volume_outlines": outlines})
        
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
            chapter_outlines.append(chapter_outline)
            return self.update_project(project_id, {"chapter_outlines": chapter_outlines})
        return None
    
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
        status: str = "draft"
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
            "draft_history": [],
            "feedback_history": [],
            "created_at": now,
            "updated_at": now
        }

        batches = project.get("review_batches") or []
        batches.append(batch)
        self.update_project(project_id, {"review_batches": batches})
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

        project.update({
            "chapters": chapters,
            "review_batches": batches,
            "reviews": reviews,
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
