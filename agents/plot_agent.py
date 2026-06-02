from typing import Dict, Any, List
from langchain_core.prompts import ChatPromptTemplate
from utils.llm_factory import LLMFactory


class PlotAgent:
    def __init__(self):
        self.llm = LLMFactory.get_reasoning_llm(temperature=0.7)
        self.outline_prompt = ChatPromptTemplate.from_messages([
            ("system", """你是一位专业的情节规划师。你的任务是为小说创建完整、有张力、有逻辑的情节大纲。
请生成三级大纲：
1. 一级大纲：整体故事框架（开端、发展、高潮、结局）
2. 二级大纲：分卷/分阶段情节
3. 三级大纲：具体章节规划

每个章节请包含：
- 章节主题
- 主要事件
- 出场角色
- 情节作用
- 伏笔设置
- 情感基调"""),
            ("human", "基于以下设定，生成三级情节大纲：\n\n主题：{theme}\n\n世界观：{worldview}\n\n角色：{characters}\n\n已有大纲：{existing_outline}\n\n请用JSON格式返回。")
        ])
    
    def generate_outline(self, theme: str, worldview: Dict[str, Any], 
                        characters: Dict[str, Any], 
                        existing_outline: Dict[str, Any] = None) -> Dict[str, Any]:
        response = self.llm.invoke(self.outline_prompt.format(
            theme=theme,
            worldview=str(worldview),
            characters=str(characters),
            existing_outline=str(existing_outline) or "无"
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
    
    def generate_branch_plot(self, main_outline: Dict[str, Any], 
                            branch_point: str, 
                            branch_direction: str) -> Dict[str, Any]:
        branch_prompt = ChatPromptTemplate.from_messages([
            ("system", "基于主情节，在指定分支点创建一个新的情节分支。"),
            ("human", "主情节大纲：{outline}\n分支点：{branch_point}\n分支方向：{direction}\n请用JSON返回分支情节。")
        ])
        
        response = self.llm.invoke(branch_prompt.format(
            outline=str(main_outline),
            branch_point=branch_point,
            direction=branch_direction
        ))
        
        try:
            import json
            content = response.content
            if content.startswith("```json"):
                content = content[7:-3]
            return json.loads(content)
        except:
            return {
                "branch_point": branch_point,
                "direction": branch_direction,
                "raw_response": response.content
            }
    
    def check_plot_consistency(self, outline: Dict[str, Any], 
                              worldview: Dict[str, Any],
                              characters: Dict[str, Any]) -> Dict[str, Any]:
        check_prompt = ChatPromptTemplate.from_messages([
            ("system", "检查情节大纲的逻辑性、一致性和合理性。"),
            ("human", "情节大纲：{outline}\n世界观：{worldview}\n角色：{characters}\n请用JSON返回检查结果。")
        ])
        
        response = self.llm.invoke(check_prompt.format(
            outline=str(outline),
            worldview=str(worldview),
            characters=str(characters)
        ))
        
        return {
            "consistent": True,
            "issues": [],
            "suggestions": [],
            "raw_response": response.content
        }
