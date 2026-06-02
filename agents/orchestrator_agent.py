from typing import Dict, Any, List, Optional
from langchain_core.prompts import ChatPromptTemplate
from utils.llm_factory import LLMFactory


class OrchestratorAgent:
    def __init__(self):
        self.llm = LLMFactory.get_reasoning_llm(temperature=0.6)
        
    def plan_workflow(self, user_request: str, project_state: Dict[str, Any]) -> Dict[str, Any]:
        plan_prompt = ChatPromptTemplate.from_messages([
            ("system", """你是小说创作多Agent系统的总控。根据用户请求和当前项目状态，规划下一步工作流程。

可用Agent：
1. WorldviewAgent - 世界观设定
2. CharacterAgent - 人物设定
3. PlotAgent - 情节规划
4. WritingAgent - 写作
5. QualityCheckAgent - 质量检查

请分析当前状态，规划下一步操作。"""),
            ("human", """用户请求：{user_request}

项目当前状态：
{project_state}

请规划下一步工作流程（JSON格式）：""")
        ])
        
        response = self.llm.invoke(plan_prompt.format(
            user_request=user_request,
            project_state=str(project_state)
        ))
        
        try:
            import json
            content = response.content
            if content.startswith("```json"):
                content = content[7:-3]
            return json.loads(content)
        except:
            return {
                "next_step": "analyze_request",
                "agents_to_invoke": [],
                "raw_response": response.content
            }
    
    def coordinate_agents(self, task: str, agent_results: Dict[str, Any]) -> Dict[str, Any]:
        coord_prompt = ChatPromptTemplate.from_messages([
            ("system", "协调各Agent的工作，整合结果，做出最终决策。"),
            ("human", """任务：{task}

各Agent结果：
{agent_results}

请整合并决策（JSON格式）：""")
        ])
        
        response = self.llm.invoke(coord_prompt.format(
            task=task,
            agent_results=str(agent_results)
        ))
        
        return {
            "decision": "proceed",
            "integrated_result": {},
            "raw_response": response.content
        }
    
    def resolve_conflicts(self, conflicts: List[Dict[str, Any]], 
                        project_state: Dict[str, Any]) -> Dict[str, Any]:
        resolve_prompt = ChatPromptTemplate.from_messages([
            ("system", "解决Agent之间或内容之间的冲突，确保一致性。"),
            ("human", """冲突列表：
{conflicts}

项目状态：
{project_state}

请提出解决方案（JSON格式）：""")
        ])
        
        response = self.llm.invoke(resolve_prompt.format(
            conflicts=str(conflicts),
            project_state=str(project_state)
        ))
        
        return {
            "resolution": "accept_majority",
            "details": {},
            "raw_response": response.content
        }
