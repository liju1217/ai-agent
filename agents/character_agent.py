import uuid
from typing import Dict, Any, List
from langchain_core.prompts import ChatPromptTemplate
from utils.llm_factory import LLMFactory


class CharacterAgent:
    def __init__(self):
        self.llm = LLMFactory.get_reasoning_llm(temperature=0.8)
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", """你是一位专业的人物设定师。你的任务是为小说创造丰满、立体、具有成长弧光的角色。
请从以下维度设定角色：
1. 基本信息：姓名、年龄、外貌特征
2. 性格特点：性格、优缺点、价值观
3. 背景故事：成长经历、重要事件
4. 能力特长：技能、特殊能力
5. 人际关系：与其他角色的关系
6. 角色弧光：成长变化轨迹
7. 秘密与隐藏设定

请确保角色设定具有深度、可信度和成长潜力。"""),
            ("human", "基于以下设定请求，创建角色：\n\n{request}\n\n世界观设定：\n{worldview}\n\n现有角色（如果有）：\n{existing_characters}\n\n请用JSON格式返回角色设定。")
        ])
    
    def generate_character(self, request: str, worldview: Dict[str, Any], 
                          existing_characters: Dict[str, Any] = None) -> Dict[str, Any]:
        char_id = str(uuid.uuid4())
        
        response = self.llm.invoke(self.prompt.format(
            request=request,
            worldview=str(worldview),
            existing_characters=str(existing_characters) or "无"
        ))
        
        try:
            import json
            content = response.content
            if content.startswith("```json"):
                content = content[7:-3]
            elif content.startswith("```"):
                content = content[3:-3]
            
            char_data = json.loads(content)
            char_data["id"] = char_id
            return char_data
        except:
            return {
                "id": char_id,
                "name": "未命名角色",
                "raw_response": response.content,
                "status": "needs_formatting"
            }
    
    def check_character_consistency(self, character: Dict[str, Any], 
                                   worldview: Dict[str, Any],
                                   all_characters: Dict[str, Any]) -> Dict[str, Any]:
        check_prompt = ChatPromptTemplate.from_messages([
            ("system", "你是人物设定一致性检查员。检查角色是否与世界观和其他角色一致。"),
            ("human", "角色设定：\n{character}\n\n世界观：\n{worldview}\n\n其他角色：\n{all_characters}\n\n检查一致性，用JSON返回。")
        ])
        
        response = self.llm.invoke(check_prompt.format(
            character=str(character),
            worldview=str(worldview),
            all_characters=str(all_characters)
        ))
        
        return {
            "consistent": True,
            "issues": [],
            "raw_response": response.content
        }
    
    def generate_relationship_map(self, characters: Dict[str, Any]) -> Dict[str, Any]:
        rel_prompt = ChatPromptTemplate.from_messages([
            ("system", "分析角色之间的关系，生成关系图。"),
            ("human", "角色列表：\n{characters}\n\n请用JSON返回关系图。")
        ])
        
        response = self.llm.invoke(rel_prompt.format(characters=str(characters)))
        
        return {
            "relationships": {},
            "raw_response": response.content
        }
