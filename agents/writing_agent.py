from typing import Dict, Any, List
from utils.llm_factory import LLMFactory

class WritingAgent:
    def __init__(self):
        self.llm = LLMFactory()
    
    def write_chapter(self, chapter_plan: Dict[str, Any], 
                     volume_outline: Dict[str, Any],
                     previous_chapters: List[Dict[str, Any]] = None,
                     memories: List[Dict[str, Any]] = None,
                     knowledge_base: Dict[str, str] = None,
                     feedback: str = None,
                     rule_context: str = "",
                     story_context: str = "") -> Dict[str, Any]:
        system_prompt = """你是一位专业的小说作家。请根据章节规划撰写精彩的小说内容。
要求：
1. 语言风格流畅中文，可严肃可轻快
2. 符合卷大纲的整体风格
3. 与前序章节保持极其连贯的逻辑与剧情
4. 严格参照【关键动态记忆】来确保主角状态和物品等设定不出错
5. 内容要充实，有细节描写，但**必须快速推动剧情发展**，禁止在同一个场景里进行过度的心理描写注水！
6. 【关键要求】本章字数绝对不能少于2500字，请详细展开场景描写、人物互动。每章必须有完整的起承转合，**绝对禁止在打斗或危机发生的最关键一秒“戛然而止”（不要故意留这种断层的悬念）**，要把当前的危机或动作在本章内推进并交代清楚！
7. 【无缝衔接】：必须紧接上一章末尾的剧情、场景、动作和对话往下写，严禁凭空跳跃场景或开启毫不相关的支线！
8. 【最高优先级约束】：如果你的“本章规划”与“上一章末尾原文”发生冲突，请**绝对以“上一章末尾原文”为准**！上一章结尾出现的任何新角色、新危机，你必须在这一章开头立刻给出合理的反应和后续动作！

只输出小说正文，不要输出其他内容。
"""
        
        prompt = f"请根据以下规划撰写第{chapter_plan.get('chapter_number')}章《{chapter_plan.get('chapter_title')}》：\n"
        prompt += f"本章目标：{chapter_plan.get('chapter_objective')}\n"
        prompt += f"主要场景：{chapter_plan.get('main_scenes')}\n"
        prompt += f"关键事件：{chapter_plan.get('key_events')}\n"
        if chapter_plan.get('foreshadowing_and_callbacks'):
            prompt += f"伏笔与回收：{chapter_plan.get('foreshadowing_and_callbacks')}\n"
        prompt += f"结尾钩子：{chapter_plan.get('ending_hook')}\n"
        
        prompt += f"\n\n【卷大纲核心冲突】：{volume_outline.get('core_conflict', '')}"
        
        chapter_summaries = volume_outline.get('chapter_summaries', [])
        if chapter_summaries:
            prompt += f"\n\n【本卷章节大纲总览（供你了解本章在全卷中的宏观位置和前后文）】：\n"
            for summary in chapter_summaries:
                if summary.get('chapter_number', 0) <= chapter_plan.get('chapter_number', 0) + 2:
                    prefix = "👉 (你要写的当前章)" if summary.get('chapter_number') == chapter_plan.get('chapter_number') else "-"
                    prompt += f"{prefix} 第{summary.get('chapter_number')}章《{summary.get('title')}》: {summary.get('summary')}\n"
        
        if previous_chapters:
            prompt += f"\n\n【前序剧情实际线索】（供你维持剧情连贯）：\n"
            for chap in previous_chapters[-4:-1]:
                summary_text = chap.get('summary')
                if not summary_text:
                    content = chap.get('content', '')
                    summary_text = content[:200] + "..." if content else "无内容"
                prompt += f"- 第{chap.get('number')}章《{chap.get('title', '')}》剧情概要：{summary_text}\n"
            
            if len(previous_chapters) > 0:
                last_chap = previous_chapters[-1]
                content = last_chap.get('content', '')
                tail_content = content[-1800:] if len(content) > 1800 else content
                prompt += f"\n\n=== 【上一章（第{last_chap.get('number')}章）末尾原文（你的正文开头必须紧接此处续写，保持场景和对话连贯）】 ===\n...(前略)...\n{tail_content}\n"
                prompt += f"【强制指令】：你的本章正文开头，必须自然顺应上方“上一章末尾原文”的场景、对话与氛围，不要发生任何断层或生硬的支线跳跃！\n"
        
        if memories:
            prompt += f"\n\n【关键动态记忆（前情状态同步）】：\n"
            recent_memories = list(reversed(memories))
            status_mems = [m for m in recent_memories if m.get('type') == 'protagonist_status'][:3]
            other_mems = [m for m in recent_memories if m.get('type') != 'protagonist_status'][:12]
            for mem in status_mems:
                prompt += f"- [🔥最新主角状态] {mem.get('content')}\n"
            for mem in other_mems:
                prompt += f"- [{mem.get('type')}] {mem.get('content')}\n"
                
        if knowledge_base:
            if knowledge_base.get("world_view"): prompt += f"\n\n世界观设定：\n{knowledge_base['world_view']}"
            if knowledge_base.get("synopsis"): prompt += f"\n\n整体大纲：\n{knowledge_base['synopsis']}"
            if knowledge_base.get("characters"): prompt += f"\n\n主要人物：\n{knowledge_base['characters']}"
            
        if feedback:
            prompt += f"\n\n【用户给出的重写意见/要求】：\n{feedback}\n请务必在撰写本章正文时满足上述要求！"
        if story_context:
            prompt += f"\n\n【结构化连续性账本（人物状态、时间地点、未闭合线索）】：\n{story_context}"
        if rule_context:
            prompt += f"\n\n{rule_context}"
        
        content = self.llm.call_writing(prompt, system_prompt)
        
        return {
            "chapter_number": chapter_plan.get("chapter_number"),
            "chapter_title": chapter_plan.get("chapter_title"),
            "content": content,
            "word_count": len(content)
        }
