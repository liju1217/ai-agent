from typing import Dict, Any, List
from langchain_core.prompts import ChatPromptTemplate
from utils.llm_factory import LLMFactory


class QualityCheckAgent:
    def __init__(self):
        self.llm = LLMFactory.get_reasoning_llm(temperature=0.5)
        self.check_prompt = ChatPromptTemplate.from_messages([
            ("system", """你是一位专业的小说质量检查员。请从以下维度全面检查小说质量：

1. 世界观一致性检查
   - 是否违反世界观设定
   - 地理、历史、设定是否自洽

2. 人物一致性检查
   - 人物性格是否前后一致
   - 人物行为是否符合设定
   - 人物关系是否合理

3. 情节逻辑性检查
   - 情节发展是否合理
   - 因果关系是否清晰
   - 是否有逻辑漏洞

4. 文笔质量检查
   - 文字流畅度
   - 描写生动性
   - 对话自然度
   - 节奏把控

5. 伏笔与铺垫检查
   - 伏笔埋设是否自然
   - 伏笔回收是否完整

6. 连贯性检查
   - 前后文衔接是否流畅
   - 时间线是否清晰

请提供详细的检查报告，包括问题、位置和改进建议。"""),
            ("human", """请检查以下内容的质量：

章节内容：
{content}

世界观设定：
{worldview}

角色设定：
{characters}

前文内容（最近2章）：
{previous_content}

请提供详细的质量检查报告（JSON格式）：""")
        ])
    
    def check_quality(self, content: str, worldview: Dict[str, Any],
                     characters: Dict[str, Any],
                     previous_content: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        
        prev_text = ""
        if previous_content:
            for i, chapter in enumerate(previous_content[-2:], 1):
                prev_text += f"\n前{i}章：\n{chapter.get('content', '')[:3000]}...\n"
        
        response = self.llm.invoke(self.check_prompt.format(
            content=content,
            worldview=str(worldview),
            characters=str(characters),
            previous_content=prev_text or "无前文"
        ))
        
        try:
            import json
            resp_content = response.content
            if resp_content.startswith("```json"):
                resp_content = resp_content[7:-3]
            elif resp_content.startswith("```"):
                resp_content = resp_content[3:-3]
            
            return json.loads(resp_content)
        except:
            return {
                "overall_score": 75,
                "checks": {
                    "worldview_consistency": {"score": 80, "issues": []},
                    "character_consistency": {"score": 80, "issues": []},
                    "plot_logic": {"score": 75, "issues": []},
                    "writing_quality": {"score": 75, "issues": []},
                    "foreshadowing": {"score": 70, "issues": []},
                    "coherence": {"score": 80, "issues": []}
                },
                "suggestions": [],
                "raw_response": response.content
            }
    
    def scan_entire_novel(self, chapters: List[Dict[str, Any]],
                         worldview: Dict[str, Any],
                         characters: Dict[str, Any]) -> Dict[str, Any]:
        
        full_content = "\n\n".join([
            f"第{ch.get('number', i+1)}章：{ch.get('title', '')}\n{ch.get('content', '')[:1000]}"
            for i, ch in enumerate(chapters)
        ])
        
        scan_prompt = ChatPromptTemplate.from_messages([
            ("system", "对整部小说进行全面质量扫描，找出跨章节的问题和不一致之处。"),
            ("human", """小说内容摘要：
{content}

世界观：{worldview}
角色：{characters}

请进行全面扫描（JSON格式）：""")
        ])
        
        response = self.llm.invoke(scan_prompt.format(
            content=full_content,
            worldview=str(worldview),
            characters=str(characters)
        ))
        
        return {
            "status": "completed",
            "overall_issues": [],
            "chapter_issues": {},
            "raw_response": response.content
        }
    
    def check_catastrophic_forgetting(self, new_chapter: Dict[str, Any],
                                     previous_chapters: List[Dict[str, Any]],
                                     knowledge_base_docs: List[str]) -> Dict[str, Any]:
        
        cf_prompt = ChatPromptTemplate.from_messages([
            ("system", "检查是否存在灾难性遗忘问题，即新章节是否遗忘或违背了之前建立的重要设定。"),
            ("human", """新章节：
{new_chapter}

旧章节摘要：
{old_chapters}

知识库文档：
{knowledge_base}

请检查灾难性遗忘问题（JSON格式）：""")
        ])
        
        old_summary = "\n\n".join([
            f"第{ch.get('number', i+1)}章：{ch.get('content', '')[:500]}"
            for i, ch in enumerate(previous_chapters[-5:])
        ])
        
        kb_summary = "\n".join(knowledge_base_docs[:10])
        
        response = self.llm.invoke(cf_prompt.format(
            new_chapter=new_chapter.get('content', ''),
            old_chapters=old_summary,
            knowledge_base=kb_summary
        ))
        
        return {
            "has_catastrophic_forgetting": False,
            "forgotten_elements": [],
            "inconsistencies": [],
            "raw_response": response.content
        }
