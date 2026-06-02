import os
import json
import uuid
from datetime import datetime
from typing import Dict, List, Any, Optional
from config import settings
from knowledge_base.vector_store import NovelKnowledgeBase


class ProjectManager:
    def __init__(self):
        os.makedirs(settings.PROJECTS_DIR, exist_ok=True)
        os.makedirs(settings.VERSIONS_DIR, exist_ok=True)
        self.projects_file = os.path.join(settings.DATA_DIR, "projects.json")
        self._load_projects()
    
    def _load_projects(self):
        if os.path.exists(self.projects_file):
            with open(self.projects_file, 'r', encoding='utf-8') as f:
                self.projects = json.load(f)
        else:
            self.projects = {}
    
    def _save_projects(self):
        with open(self.projects_file, 'w', encoding='utf-8') as f:
            json.dump(self.projects, f, ensure_ascii=False, indent=2)
    
    def create_project(self, name: str, description: str = "") -> Dict[str, Any]:
        project_id = str(uuid.uuid4())
        project_dir = os.path.join(settings.PROJECTS_DIR, project_id)
        os.makedirs(project_dir, exist_ok=True)
        
        project = {
            "id": project_id,
            "name": name,
            "description": description,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "current_version": 1,
            "branches": {
                "main": {
                    "active": True,
                    "created_at": datetime.now().isoformat()
                }
            },
            "worldview": {},
            "characters": {},
            "plot_outline": {},
            "chapters": [],
            "human_reviews": []
        }
        
        self.projects[project_id] = project
        self._save_projects()
        
        kb = NovelKnowledgeBase(project_id)
        return project
    
    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        return self.projects.get(project_id)
    
    def list_projects(self) -> List[Dict[str, Any]]:
        return list(self.projects.values())
    
    def update_project(self, project_id: str, updates: Dict[str, Any]):
        if project_id in self.projects:
            self.projects[project_id].update(updates)
            self.projects[project_id]["updated_at"] = datetime.now().isoformat()
            self._save_projects()
            
            if "worldview" in updates or "characters" in updates or "chapters" in updates:
                self._sync_to_knowledge_base(project_id)
    
    def _sync_to_knowledge_base(self, project_id: str):
        kb = NovelKnowledgeBase(project_id)
        project = self.projects[project_id]
        
        kb.clear()
        
        if project.get("worldview"):
            kb.add_document(
                json.dumps(project["worldview"], ensure_ascii=False),
                {"type": "worldview"}
            )
        
        if project.get("characters"):
            for char_id, char_data in project["characters"].items():
                kb.add_document(
                    json.dumps(char_data, ensure_ascii=False),
                    {"type": "character", "character_id": char_id}
                )
        
        if project.get("chapters"):
            for chapter in project["chapters"]:
                kb.add_document(
                    chapter.get("content", ""),
                    {"type": "chapter", "chapter_number": chapter.get("number"), "title": chapter.get("title")}
                )
    
    def save_version(self, project_id: str, version_name: str = "") -> Dict[str, Any]:
        if project_id not in self.projects:
            raise ValueError("Project not found")
        
        project = self.projects[project_id]
        version = {
            "version_id": str(uuid.uuid4()),
            "project_id": project_id,
            "version_number": project["current_version"] + 1,
            "version_name": version_name or f"v{project['current_version'] + 1}",
            "created_at": datetime.now().isoformat(),
            "data": project.copy()
        }
        
        version_file = os.path.join(settings.VERSIONS_DIR, f"{project_id}_{version['version_id']}.json")
        with open(version_file, 'w', encoding='utf-8') as f:
            json.dump(version, f, ensure_ascii=False, indent=2)
        
        project["current_version"] += 1
        self._save_projects()
        
        return version
    
    def add_human_review(self, project_id: str, chapter_number: int, feedback: str, suggestions: List[str]):
        if project_id not in self.projects:
            raise ValueError("Project not found")
        
        review = {
            "id": str(uuid.uuid4()),
            "chapter_number": chapter_number,
            "feedback": feedback,
            "suggestions": suggestions,
            "created_at": datetime.now().isoformat(),
            "status": "pending"
        }
        
        self.projects[project_id]["human_reviews"].append(review)
        self._save_projects()
        return review
    
    def get_human_reviews(self, project_id: str, chapter_number: Optional[int] = None) -> List[Dict[str, Any]]:
        if project_id not in self.projects:
            return []
        
        reviews = self.projects[project_id]["human_reviews"]
        if chapter_number is not None:
            reviews = [r for r in reviews if r["chapter_number"] == chapter_number]
        
        return reviews
