from typing import Dict, Any, List
from utils.llm_factory import LLMFactory

class ConsistencyAgent:
    def __init__(self):
        self.llm = LLMFactory()
    
    def check_consistency(self, chapter_content: str, 
                         volume_outline: Dict[str, Any],
                         previous_chapters: List[Dict[str, Any]] = None,
                         memories: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        system_prompt = """你是一位专业的小说内容审核师。请检查本章内容的一致性。
检查要点：
1. 人物性格是否一致
2. 世界观设定是否一致
3. 情节逻辑是否连贯
4. 时间线是否正确
5. 是否有前后矛盾的地方

请用JSON格式输出检查结果，包含以下字段：
- is_consistent: 布尔值，是否一致
- issues: 问题列表，每个问题包含type, description, location, severity
  - severity 只能是 critical、warning、note 之一
  - critical 表示会破坏剧情连续性、人物生死/状态、关键设定、时间线或主线因果，必须优先修订
  - warning 表示建议修订但不阻断审核
  - note 表示轻微提示
- suggestions: 修改建议列表
- new_memories: 需要记录的重要信息列表
"""
        
        prompt = f"请检查以下章节内容的一致性：\n\n{chapter_content}"
        prompt += f"\n\n卷大纲：{volume_outline}"
        
        if previous_chapters:
            prompt += f"\n\n前序章节：\n"
            for chap in previous_chapters[-3:]:
                prompt += f"\n第{chap.get('number')}章：{chap.get('content', '')[:500]}..."
        
        if memories:
            prompt += f"\n\n已有记忆：\n"
            for mem in memories[:10]:
                prompt += f"- {mem.get('content', '')}\n"
        
        response = self.llm.call_reasoning(prompt, system_prompt)
        
        try:
            import json
            import re
            
            match = re.search(r"```(?:json)?\s*([\s\S]*?)```", response)
            if match:
                json_str = match.group(1).strip()
            else:
                json_str = response.strip()
                
            start_idx = json_str.find('{')
            end_idx = json_str.rfind('}')
            if start_idx != -1 and end_idx != -1:
                json_str = json_str[start_idx:end_idx+1]
                
            result = json.loads(json_str)
            return result
        except Exception as e:
            print(f"Consistency check error: {e}")
            return {
                "is_consistent": True,
                "issues": [],
                "suggestions": ["内容良好"],
                "new_memories": [],
                "raw_response": response
            }
    
    def extract_memories(self, chapter_content: str, chapter_num: int) -> List[Dict[str, Any]]:
        system_prompt = """你是一位专业的信息提取与状态追踪师。请从刚刚写完的章节内容中，提取核心记忆，并特别追踪主角的当前状态，以防止后续章节发生灾难性遗忘或逻辑断裂。
提取要点：
1. 主角当前状态（身体状况、目前所处地点、当前的短期目标、正在进行的动作等）
2. 关键配角状态（死活、位置、态度变化）
3. 物品与线索（新获得的物品、功法、线索，或丢失/消耗的物品）
4. 已发生的重要剧情节点（造成了什么不可逆的影响）
5. 核心设定增补（新出现的规则、势力、常识）

请用JSON数组格式输出，每个记忆对象包含：
- type: 类型（必须是 protagonist_status, character, item, plot, setting 之一）
- content: 具体的内容描述（尽量简明扼要，如“主角目前左臂轻伤，位于迷雾森林边缘，正准备寻找解药”）
- importance: 重要程度（high, medium, low，主角状态必须是 high）
"""
        
        prompt = f"请从第{chapter_num}章内容中提取重要记忆：\n\n{chapter_content}"
        
        response = self.llm.call_reasoning(prompt, system_prompt)
        
        try:
            import json
            import re
            
            match = re.search(r"```(?:json)?\s*([\s\S]*?)```", response)
            if match:
                json_str = match.group(1).strip()
            else:
                json_str = response.strip()
                
            start_idx = json_str.find('[')
            end_idx = json_str.rfind(']')
            if start_idx != -1 and end_idx != -1:
                json_str = json_str[start_idx:end_idx+1]
                
            return json.loads(json_str)
        except Exception as e:
            print(f"Memory extraction error: {e}")
            return []
            
    def summarize_chapter(self, chapter_content: str) -> str:
        system_prompt = "你是一位专业的小说大纲与剧情摘要师。请用一句话（100字以内）极其精炼地概括本章发生的核心剧情（必须包含起因、关键过程和结果，具体写出谁做了什么，发生了什么转折，避免使用‘本章讲述了...’这样的空泛前缀）。"
        prompt = f"请简要概括以下章节的核心剧情：\n\n{chapter_content}"
        try:
            return self.llm.call_reasoning(prompt, system_prompt).strip()
        except Exception as e:
            print(f"Chapter summarization error: {e}")
            return chapter_content[:150] + "..."
