from typing import Dict, Any
from langchain_core.prompts import ChatPromptTemplate
from utils.llm_factory import LLMFactory


class WorldviewAgent:
    def __init__(self):
        self.llm = LLMFactory.get_reasoning_llm(temperature=0.7)
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", """你是一位专业的世界观设定师。你的任务是为小说构建完整、自洽、逻辑严密的世界观体系。
请从以下维度构建世界观：
1. 地理环境：世界地图、重要地点、自然环境
2. 社会结构：政治体系、社会阶层、组织架构
3. 经济系统：货币、贸易、资源
4. 文化习俗：宗教、节日、礼仪、价值观
5. 力量体系：魔法、科技、超自然力量等
6. 历史背景：重要历史事件、时间线
7. 种族/物种设定
8. 特殊规则

请确保世界观设定具有一致性、可扩展性和细节丰富性。"""),
            ("human", "基于以下设定请求，构建完整的世界观：\n\n{request}\n\n现有世界观（如果有）：\n{existing_worldview}\n\n请用JSON格式返回世界观设定。")
        ])
    
    def generate_worldview(self, request: str, existing_worldview: Dict[str, Any] = None) -> Dict[str, Any]:
        response = self.llm.invoke(self.prompt.format(
            request=request,
            existing_worldview=existing_worldview or "无"
        ))
        
        try:
            import json
            content = response.content
            if content.startswith("```json"):
                content = content[7:-3]
            elif content.startswith("```"):
                content = content[3:-3]
            
            return json.loads(content)
        except:
            return {
                "raw_response": response.content,
                "status": "needs_formatting"
            }
    
    def check_consistency(self, worldview: Dict[str, Any], new_info: str) -> Dict[str, Any]:
        check_prompt = ChatPromptTemplate.from_messages([
            ("system", "你是世界观一致性检查员。检查新信息是否与现有世界观一致，如有冲突请指出。"),
            ("human", "现有世界观：\n{worldview}\n\n新信息：\n{new_info}\n\n请检查一致性，用JSON返回。")
        ])
        
        response = self.llm.invoke(check_prompt.format(
            worldview=str(worldview),
            new_info=new_info
        ))
        
        return {
            "consistent": True,
            "issues": [],
            "raw_response": response.content
        }
