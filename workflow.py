from typing import Dict, Any, TypedDict, Annotated, Sequence
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
import operator

from agents import (
    WorldviewAgent,
    CharacterAgent,
    PlotAgent,
    WritingAgent,
    QualityCheckAgent,
    OrchestratorAgent
)
from knowledge_base import ProjectManager, NovelKnowledgeBase


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    project_id: str
    current_step: str
    project_data: Dict[str, Any]
    user_request: str
    agent_results: Dict[str, Any]
    human_review_required: bool
    human_feedback: Dict[str, Any]


class NovelWritingWorkflow:
    def __init__(self):
        self.project_manager = ProjectManager()
        self.orchestrator = OrchestratorAgent()
        self.worldview_agent = WorldviewAgent()
        self.character_agent = CharacterAgent()
        self.plot_agent = PlotAgent()
        self.writing_agent = WritingAgent()
        self.quality_agent = QualityCheckAgent()
        
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(AgentState)
        
        workflow.add_node("orchestrator", self._orchestrator_node)
        workflow.add_node("worldview", self._worldview_node)
        workflow.add_node("character", self._character_node)
        workflow.add_node("plot", self._plot_node)
        workflow.add_node("writing", self._writing_node)
        workflow.add_node("quality_check", self._quality_check_node)
        workflow.add_node("human_review", self._human_review_node)
        workflow.add_node("update_knowledge_base", self._update_kb_node)
        
        workflow.set_entry_point("orchestrator")
        
        workflow.add_conditional_edges(
            "orchestrator",
            self._route_from_orchestrator,
            {
                "worldview": "worldview",
                "character": "character",
                "plot": "plot",
                "writing": "writing",
                "end": END
            }
        )
        
        workflow.add_edge("worldview", "update_knowledge_base")
        workflow.add_edge("character", "update_knowledge_base")
        workflow.add_edge("plot", "update_knowledge_base")
        
        workflow.add_edge("writing", "quality_check")
        
        workflow.add_conditional_edges(
            "quality_check",
            self._route_from_quality,
            {
                "human_review": "human_review",
                "update_kb": "update_knowledge_base",
                "rewrite": "writing"
            }
        )
        
        workflow.add_edge("human_review", "update_knowledge_base")
        workflow.add_edge("update_knowledge_base", "orchestrator")
        
        return workflow.compile()
    
    def _orchestrator_node(self, state: AgentState) -> AgentState:
        project = self.project_manager.get_project(state["project_id"])
        
        workflow_plan = self.orchestrator.plan_workflow(
            state["user_request"],
            project or {}
        )
        
        state["current_step"] = workflow_plan.get("next_step", "end")
        state["agent_results"]["orchestrator"] = workflow_plan
        
        return state
    
    def _worldview_node(self, state: AgentState) -> AgentState:
        project = self.project_manager.get_project(state["project_id"])
        
        worldview = self.worldview_agent.generate_worldview(
            state["user_request"],
            project.get("worldview") if project else None
        )
        
        if project:
            self.project_manager.update_project(
                state["project_id"],
                {"worldview": worldview}
            )
        
        state["agent_results"]["worldview"] = worldview
        
        return state
    
    def _character_node(self, state: AgentState) -> AgentState:
        project = self.project_manager.get_project(state["project_id"])
        
        character = self.character_agent.generate_character(
            state["user_request"],
            project.get("worldview", {}) if project else {},
            project.get("characters", {}) if project else None
        )
        
        if project:
            characters = project.get("characters", {})
            characters[character["id"]] = character
            self.project_manager.update_project(
                state["project_id"],
                {"characters": characters}
            )
        
        state["agent_results"]["character"] = character
        
        return state
    
    def _plot_node(self, state: AgentState) -> AgentState:
        project = self.project_manager.get_project(state["project_id"])
        
        outline = self.plot_agent.generate_outline(
            state["user_request"],
            project.get("worldview", {}) if project else {},
            project.get("characters", {}) if project else {},
            project.get("plot_outline") if project else None
        )
        
        if project:
            self.project_manager.update_project(
                state["project_id"],
                {"plot_outline": outline}
            )
        
        state["agent_results"]["plot"] = outline
        
        return state
    
    def _writing_node(self, state: AgentState) -> AgentState:
        project = self.project_manager.get_project(state["project_id"])
        
        chapters = project.get("chapters", []) if project else []
        chapter_num = len(chapters) + 1
        
        chapter_outline = {}
        plot_outline = project.get("plot_outline", {}) if project else {}
        
        chapter = self.writing_agent.write_chapter(
            f"第{chapter_num}章",
            chapter_outline,
            project.get("worldview", {}) if project else {},
            project.get("characters", {}) if project else {},
            chapters[-3:] if chapters else None,
            human_feedback=state.get("human_feedback")
        )
        
        chapter_data = {
            "number": chapter_num,
            "title": f"第{chapter_num}章",
            "content": chapter["content"],
            "status": "draft"
        }
        
        if project:
            chapters.append(chapter_data)
            self.project_manager.update_project(
                state["project_id"],
                {"chapters": chapters}
            )
        
        state["agent_results"]["writing"] = chapter_data
        
        return state
    
    def _quality_check_node(self, state: AgentState) -> AgentState:
        project = self.project_manager.get_project(state["project_id"])
        chapters = project.get("chapters", []) if project else []
        latest_chapter = chapters[-1] if chapters else None
        
        if latest_chapter:
            kb = NovelKnowledgeBase(state["project_id"])
            kb_docs = [doc.page_content for doc in kb.similarity_search("all", k=10)]
            
            quality_report = self.quality_agent.check_quality(
                latest_chapter["content"],
                project.get("worldview", {}) if project else {},
                project.get("characters", {}) if project else {},
                chapters[:-1] if len(chapters) > 1 else None
            )
            
            cf_check = self.quality_agent.check_catastrophic_forgetting(
                latest_chapter,
                chapters[:-1] if len(chapters) > 1 else [],
                kb_docs
            )
            
            quality_report["catastrophic_forgetting"] = cf_check
            
            state["agent_results"]["quality_check"] = quality_report
            state["human_review_required"] = quality_report.get("needs_human_review", False) or cf_check.get("has_catastrophic_forgetting", False)
        
        return state
    
    def _human_review_node(self, state: AgentState) -> AgentState:
        state["human_review_required"] = False
        return state
    
    def _update_kb_node(self, state: AgentState) -> AgentState:
        kb = NovelKnowledgeBase(state["project_id"])
        project = self.project_manager.get_project(state["project_id"])
        
        if project:
            if project.get("worldview"):
                kb.add_document(
                    str(project["worldview"]),
                    {"type": "worldview"}
                )
            
            for char_id, char in project.get("characters", {}).items():
                kb.add_document(
                    str(char),
                    {"type": "character", "id": char_id}
                )
            
            for chapter in project.get("chapters", []):
                kb.add_document(
                    chapter.get("content", ""),
                    {"type": "chapter", "number": chapter.get("number")}
                )
        
        return state
    
    def _route_from_orchestrator(self, state: AgentState) -> str:
        return state.get("current_step", "end")
    
    def _route_from_quality(self, state: AgentState) -> str:
        if state.get("human_review_required", False):
            return "human_review"
        
        quality_result = state["agent_results"].get("quality_check", {})
        if quality_result.get("needs_rewrite", False):
            return "rewrite"
        
        return "update_kb"
    
    def run(self, project_id: str, user_request: str, 
            human_feedback: Dict[str, Any] = None) -> Dict[str, Any]:
        
        initial_state: AgentState = {
            "messages": [HumanMessage(content=user_request)],
            "project_id": project_id,
            "current_step": "analyze",
            "project_data": {},
            "user_request": user_request,
            "agent_results": {},
            "human_review_required": False,
            "human_feedback": human_feedback or {}
        }
        
        result = self.graph.invoke(initial_state)
        
        return result
