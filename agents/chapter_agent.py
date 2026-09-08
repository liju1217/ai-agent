from typing import Dict, Any, List
from utils.llm_factory import LLMFactory

class ChapterAgent:
    def __init__(self):
        self.llm = LLMFactory()
    
    def generate_chapter_plan(self, chapter_num: int, chapter_title: str, 
                            volume_outline: Dict[str, Any], 
                            previous_chapters: List[Dict[str, Any]] = None,
                            knowledge_base: Dict[str, str] = None,
                            feedback: str = None,
                            memories: List[Dict[str, Any]] = None,
                            planning_mode: str = "instruction",
                            planning_context: str = "",
                            rule_context: str = "",
                            story_context: str = "") -> Dict[str, Any]:
        system_prompt = """你是一位专业的小说章节规划师。请为指定章节生成极其详细的规划。
要求：
1. 明确本章的具体叙事目标。
2. 【核心要求】：必须提供极其详尽的场景、事件和对话规划！不要只写简略的一句话，要具体到人物动作、环境氛围和具体冲突。例如：不要写“两人发生了争吵”，要写“A因为B隐瞒了线索而质问B，B心虚反驳，最终导致团队关系出现裂痕，C在旁边试图劝架但发现了另一个可怕的真相”。
3. 规划主要场景：每个场景要有具体的环境氛围、人物动作、时间流逝和细节设定。
4. 设计关键事件：每个事件要有清晰的前因后果和冲突点。
5. 【伏笔与回收】：在规划中必须有意识地埋下伏笔（如反常的细节、未解的谜团、多余的物品），或者回收前序章节已有的伏笔，确保剧情网状交织有深度。
6. 【关键】：本章的起始场景必须无缝承接“前序章节（上一章）的结尾”，绝不能出现场景和时间的生硬断层！
7. 【最高优先级约束】：如果前序章节（上一章）结尾处出现了突发事件、新角色、新危机，本章的规划**必须优先解决或承接这些突发情况**，绝对不能无视它们直接进入原大纲剧情！

请用JSON格式输出，包含以下字段：
- chapter_objective: 本章详细叙事目标（至少50字）
- main_scenes: 极其详细的场景规划列表（每个场景字数不少于50字，必须包含环境、氛围和人物当前状态）
- key_events: 详尽的关键事件/转折点列表（每个事件字数不得少于100字，必须详细写出具体过程、台词要点和情节转折）
- foreshadowing_and_callbacks: 伏笔与回收列表（列出本章埋下的新伏笔，或回收的旧伏笔）
- ending_hook: 结尾的剧情收尾或伏笔
- story_beat: 七要素对象，包含desire、obstacle、action、turn、result、hook、state_changes
"""
        
        prompt = f"请为第{chapter_num}章《{chapter_title}》生成详细规划。\n规划模式：{planning_mode}"
        prompt += f"\n\n【卷大纲核心冲突】：{volume_outline.get('core_conflict', '')}"
        
        chapter_summaries = volume_outline.get('chapter_summaries', [])
        if chapter_summaries:
            prompt += f"\n\n【本卷章节大纲总览（供你了解本章在全卷中的宏观位置和前后文）】：\n"
            for summary in chapter_summaries:
                if summary.get('chapter_number', 0) <= chapter_num + 2:
                    prefix = "👉 (你要规划的当前章)" if summary.get('chapter_number') == chapter_num else "-"
                    prompt += f"{prefix} 第{summary.get('chapter_number')}章《{summary.get('title')}》: {summary.get('summary')}\n"
        if previous_chapters:
            prompt += f"\n\n【前序章节实际剧情概要】（供你承接前文，保证前后逻辑严密连贯）：\n"
            for chap in previous_chapters[-5:]:
                summary_text = chap.get('summary')
                if not summary_text:
                    content = chap.get('content', '')
                    summary_text = content[:250] + "..." if content else "暂无内容"
                prompt += f"- 第{chap.get('number')}章《{chap.get('title', '')}》实际剧情：{summary_text}\n"
            
            # 特别地，把上一章的最后几百字原文传给规划师，以便无缝承接微观场景与对话
            last_chap = previous_chapters[-1]
            last_content = last_chap.get('content', '')
            last_tail = last_content[-600:] if len(last_content) > 600 else last_content
            prompt += f"\n=== 【上一章（第{last_chap.get('number')}章）末尾原文（本章起点必须紧密承接此处，不要发生时间/空间断层）】 ===\n...{last_tail}\n"
            
        if knowledge_base:
            if knowledge_base.get("world_view"): prompt += f"\n\n世界观设定：\n{knowledge_base['world_view']}"
            if knowledge_base.get("synopsis"): prompt += f"\n\n整体大纲：\n{knowledge_base['synopsis']}"
            if knowledge_base.get("characters"): prompt += f"\n\n主要人物：\n{knowledge_base['characters']}"
            
        if memories:
            prompt += f"\n\n【关键动态记忆（前情状态同步）】：\n"
            recent_memories = list(reversed(memories))
            status_mems = [m for m in recent_memories if m.get('type') == 'protagonist_status'][:3]
            other_mems = [m for m in recent_memories if m.get('type') != 'protagonist_status'][:10]
            for mem in status_mems:
                prompt += f"- [🔥最新主角状态] {mem.get('content')}\n"
            for mem in other_mems:
                prompt += f"- [{mem.get('type')}] {mem.get('content')}\n"
            
        if feedback:
            prompt += f"\n\n【用户给出的重写意见/要求】：\n{feedback}\n请务必在规划本章时满足上述要求！"
        if planning_context:
            prompt += f"\n\n【本次共创输入/已选择方向】：\n{planning_context}"
        if story_context:
            prompt += f"\n\n【结构化故事状态与待回收线索】：\n{story_context}"
        if rule_context:
            prompt += f"\n\n{rule_context}"
        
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
            result["chapter_number"] = chapter_num
            result["chapter_title"] = chapter_title
            return result
        except Exception as e:
            print(f"Chapter parsing error: {e}")
            print(f"Raw response: {response}")
            return {
                "chapter_number": chapter_num,
                "chapter_title": chapter_title,
                "chapter_objective": "完成本章的叙事目标",
                "main_scenes": ["场景1", "场景2"],
                "key_events": ["关键事件1", "关键事件2"],
                "foreshadowing_and_callbacks": [],
                "story_beat": {},
                "ending_hook": "留下悬念",
                "raw_response": response
            }
