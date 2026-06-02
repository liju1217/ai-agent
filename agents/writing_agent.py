from typing import Dict, Any, List
from langchain_core.prompts import ChatPromptTemplate
from utils.llm_factory import LLMFactory


class WritingAgent:
    def __init__(self):
        self.llm = LLMFactory.get_writing_llm(temperature=0.85)
        self.long_llm = LLMFactory.get_long_context_llm(temperature=0.8)
        
        self.write_prompt = ChatPromptTemplate.from_messages([
            ("system", """你是一位专业的小说作家。你的任务是创作高质量、有感染力的小说正文。
写作要求：
1. 遵循世界观和人物设定，保持一致性
2. 注意情节节奏和叙事张力
3. 人物对话要符合性格特点
4. 场景描写要有画面感
5. 情感表达要真挚自然
6. 注意埋设和回收伏笔
7. 保持文风统一"""),
            ("human", """请根据以下信息创作章节内容：

章节主题：{chapter_theme}
章节大纲：{chapter_outline}
世界观设定：{worldview}
出场角色：{characters}
前文回顾（最近3章）：{previous_chapters}
伏笔回收要求：{foreshadowing}
人类反馈意见（如果有）：{human_feedback}

请开始写作：""")
        ])
    
    def write_chapter(self, chapter_theme: str, chapter_outline: Dict[str, Any],
                     worldview: Dict[str, Any], characters: Dict[str, Any],
                     previous_chapters: List[Dict[str, Any]] = None,
                     foreshadowing: List[str] = None,
                     human_feedback: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        
        previous_text = ""
        if previous_chapters:
            for i, chapter in enumerate(previous_chapters[-3:], 1):
                previous_text += f"\n第{i}章 ({chapter.get('title', '')}):\n{chapter.get('content', '')[:2000]}...\n"
        
        foreshadowing_text = ", ".join(foreshadowing) if foreshadowing else "无特定伏笔要求"
        
        feedback_text = ""
        if human_feedback:
            for fb in human_feedback:
                feedback_text += f"\n反馈：{fb.get('feedback', '')}\n建议：{', '.join(fb.get('suggestions', []))}\n"
        
        response = self.long_llm.invoke(self.write_prompt.format(
            chapter_theme=chapter_theme,
            chapter_outline=str(chapter_outline),
            worldview=str(worldview),
            characters=str(characters),
            previous_chapters=previous_text or "无前文",
            foreshadowing=foreshadowing_text,
            human_feedback=feedback_text or "无人类反馈"
        ))
        
        return {
            "content": response.content,
            "status": "completed"
        }
    
    def continue_writing(self, current_content: str, continuation_prompt: str,
                        worldview: Dict[str, Any], characters: Dict[str, Any],
                        previous_chapters: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        
        continue_prompt = ChatPromptTemplate.from_messages([
            ("system", "你是一位专业的小说续写作家。请基于当前内容和续写提示继续创作。"),
            ("human", """当前内容：
{current_content}

续写提示：
{continuation_prompt}

世界观：
{worldview}

角色：
{characters}

请继续写作：""")
        ])
        
        response = self.long_llm.invoke(continue_prompt.format(
            current_content=current_content,
            continuation_prompt=continuation_prompt,
            worldview=str(worldview),
            characters=str(characters)
        ))
        
        return {
            "content": response.content,
            "status": "completed"
        }
    
    def polish_chapter(self, content: str, polish_request: str = "") -> Dict[str, Any]:
        polish_prompt = ChatPromptTemplate.from_messages([
            ("system", "你是一位专业的文字编辑。请润色小说内容，提升文笔质量。"),
            ("human", """原文：
{content}

润色要求：
{polish_request}

请润色：""")
        ])
        
        response = self.llm.invoke(polish_prompt.format(
            content=content,
            polish_request=polish_request or "提升文笔流畅度、增强画面感、优化对话"
        ))
        
        return {
            "original": content,
            "polished": response.content,
            "status": "completed"
        }
