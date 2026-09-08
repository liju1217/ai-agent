from typing import Dict, Any, List
from utils.llm_factory import LLMFactory

class OutlineAgent:
    def __init__(self):
        self.llm = LLMFactory()
    
    def generate_volume_outline(self, theme: str, existing_outline: Dict[str, Any] = None, knowledge_base: Dict[str, str] = None, previous_chapters: List[Dict[str, Any]] = None, memories: List[Dict[str, Any]] = None, vol_num: int = 1, start_chapter: int = 1, rule_context: str = "", profile_context: str = "") -> Dict[str, Any]:
        system_prompt = f"""你是一位专业的小说大纲规划师。请根据用户的要求，生成相应阶段（可以是单卷大纲，也可以是全书几个大阶段的结构）的完整大纲。
要求：
1. 卷名要吸引人
2. 章节数必须严格按照用户的要求（如果用户未指定，则默认10-20章）
3. 【极度重要】：当前你正在生成第 {vol_num} 卷大纲，本卷的第一章序号必须是第 {start_chapter} 章！你输出的 chapter_summaries 中的 chapter_number 必须从 {start_chapter} 开始递增！
4. 核心冲突要清晰明确，推动故事主线进展。
5. 结构包括：开端、发展、高潮、结尾（注意：大纲的每章梗概应该包含完整的起承转合，不要强行为了悬念而在关键动作中间切断）。
6. 【剧情丰满度】：每章必须提供**极其详细的剧情概要（至少 200 字以上）**。要写出具体的事件发展、场景转换、主角的具体行动与智斗/战斗细节，禁止只写“主角遇到了危险并逃脱”这类空泛的话！因为 AI 写手将依靠你的梗概扩写 3000 字，如果梗概太短，会导致后续写作严重注水。
7. 【无缝连贯性】：**前后章节必须严密相扣！** 第N章的结尾事件与第N+1章的开端必须是紧密衔接的，绝对不允许出现剧情断层、时间线跳跃或突兀的场景切换。
8. 【伏笔与回收】：大纲必须具有网状结构！要求在部分章节的梗概中明确写出“埋下了某某伏笔（如某件道具、某句奇怪的话）”，并在后续章节明确写出“回收了某某伏笔”。这能极大提升小说的悬疑感和深度。

请用JSON格式输出，包含以下字段：
- volume_name: 卷名
- chapter_count: 建议章节数
- core_conflict: 核心冲突（一句话）
- structure: 包含beginning, development, climax, ending_suspense的对象
- chapter_summaries: 章节梗概列表，每个包含chapter_number, title, summary
"""
        
        prompt = f"小说主题/修改意见：\n{theme}"
        if existing_outline:
            prompt += f"\n\n这是目前已有的旧大纲：\n{existing_outline}\n\n【极其重要的要求】：\n1. 请根据上述修改意见，重新生成一份**完整**的新大纲。\n2. 如果用户要求增加章节数（如扩充到50章），你必须**彻底重新构思和分配**所有章节的剧情节奏！\n3. **绝对不允许**原封不动地照抄旧大纲的前面章节然后只在后面追加！前面的章节剧情也必须被重新打散、细化、扩写。\n4. 必须输出一个完整的、经过全局重新规划的全新JSON大纲。"
        else:
            prompt = f"请为以下主题生成第 {vol_num} 卷大纲（章节编号从第 {start_chapter} 章开始）：\n{theme}"
            
        if knowledge_base:
            if knowledge_base.get("world_view"): prompt += f"\n\n世界观设定：\n{knowledge_base['world_view']}"
            if knowledge_base.get("synopsis"): prompt += f"\n\n整体大纲：\n{knowledge_base['synopsis']}"
            if knowledge_base.get("characters"): prompt += f"\n\n主要人物：\n{knowledge_base['characters']}"
            
        if previous_chapters:
            prompt += f"\n\n【前一卷/前一阶段的末尾剧情参考】：\n"
            for chap in previous_chapters:
                prompt += f"第{chap.get('number')}章：{chap.get('content', '')[:500]}...\n"
                
        if memories:
            prompt += f"\n\n【关键动态记忆（前卷状态同步）】：\n"
            recent_memories = list(reversed(memories))
            status_mems = [m for m in recent_memories if m.get('type') == 'protagonist_status'][:3]
            other_mems = [m for m in recent_memories if m.get('type') != 'protagonist_status'][:15]
            for mem in status_mems:
                prompt += f"- [🔥最新主角状态] {mem.get('content')}\n"
            for mem in other_mems:
                prompt += f"- [{mem.get('type')}] {mem.get('content')}\n"
        if profile_context:
            prompt += f"\n\n【项目创作档案】：\n{profile_context}"
        if rule_context:
            prompt += f"\n\n{rule_context}"
        
        response = self.llm.call_reasoning(prompt, system_prompt)
        
        try:
            import json
            import re
            
            # 尝试提取被 markdown 代码块包裹的 JSON
            match = re.search(r"```(?:json)?\s*([\s\S]*?)```", response)
            if match:
                json_str = match.group(1).strip()
            else:
                json_str = response.strip()
                
            # 清理可能存在的首尾多余字符（有时大模型会输出多余的文本）
            start_idx = json_str.find('{')
            end_idx = json_str.rfind('}')
            if start_idx != -1 and end_idx != -1:
                json_str = json_str[start_idx:end_idx+1]
                
            result = json.loads(json_str)
            return result
        except Exception as e:
            print(f"Outline parsing error: {e}")
            print(f"Raw response: {response}")
            return {
                "volume_name": "第一卷",
                "chapter_count": 10,
                "core_conflict": theme,
                "structure": {
                    "beginning": "故事的开端",
                    "development": "情节的发展",
                    "climax": "故事的高潮",
                    "ending_suspense": "结尾的悬念"
                },
                "chapter_summaries": [{"chapter_number": i+1, "title": f"第{i+1}章", "summary": "章节内容"} for i in range(10)],
                "raw_response": response
            }
