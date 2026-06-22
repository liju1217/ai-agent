import os
import json
from typing import Dict, Any, List
from config import settings

class MemoryManager:
    def __init__(self, project_id: str):
        self.project_id = project_id
        self.memories_dir = settings.MEMORIES_DIR
        os.makedirs(self.memories_dir, exist_ok=True)
        self.memory_file = os.path.join(self.memories_dir, f"{project_id}_memories.json")
        self.memories = self._load_memories()
    
    def _load_memories(self) -> List[Dict[str, Any]]:
        if os.path.exists(self.memory_file):
            with open(self.memory_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return []
    
    def _save_memories(self):
        with open(self.memory_file, "w", encoding="utf-8") as f:
            json.dump(self.memories, f, ensure_ascii=False, indent=2)
    
    def add_memory(self, memory_type: str, content: str, metadata: Dict[str, Any] = None) -> Dict[str, Any]:
        memory = {
            "id": str(len(self.memories) + 1),
            "type": memory_type,
            "content": content,
            "metadata": metadata or {},
            "created_at": self._get_timestamp()
        }
        self.memories.append(memory)
        self._save_memories()
        return memory
    
    def get_relevant_memories(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        relevant = []
        query_lower = query.lower()
        
        for memory in self.memories:
            if query_lower in memory["content"].lower():
                relevant.append(memory)
        
        return sorted(relevant, key=lambda x: x["created_at"], reverse=True)[:limit]
    
    def get_relevant_memories_for_text(self, text: str, limit: int = 10) -> List[Dict[str, Any]]:
        if not text:
            # 如果没有输入文本，返回最新的状态记忆和部分最新的其他记忆
            status_mems = [m for m in self.memories if m.get('type') == 'protagonist_status']
            status_mems = sorted(status_mems, key=lambda x: x.get('created_at', ''), reverse=True)[:3]
            status_ids = {m['id'] for m in status_mems}
            other_mems = [m for m in self.memories if m['id'] not in status_ids]
            other_mems = sorted(other_mems, key=lambda x: x.get('created_at', ''), reverse=True)[:limit]
            return status_mems + other_mems

        # 1. 提取并保留最新的主角状态记忆（最多3条）
        status_mems = [m for m in self.memories if m.get('type') == 'protagonist_status']
        status_mems = sorted(status_mems, key=lambda x: x.get('created_at', ''), reverse=True)[:3]
        status_ids = {m['id'] for m in status_mems}
        
        # 2. 对其余记忆计算与当前文本的关键字重合度
        other_mems = [m for m in self.memories if m['id'] not in status_ids]
        if not other_mems:
            return status_mems
            
        import re
        # 提取英文单词作为英文关键词
        english_words = set(re.findall(r'[a-zA-Z]{2,}', text.lower()))
        
        # 提取中文 2-gram 和 3-gram 作为中文关键词，解决无分词下的中文匹配问题
        clean_chinese = "".join(re.findall(r'[\u4e00-\u9fa5]+', text))
        chinese_ngrams = set()
        for n in (2, 3):
            for i in range(len(clean_chinese) - n + 1):
                chinese_ngrams.add(clean_chinese[i:i+n])
        
        scored_mems = []
        for mem in other_mems:
            content = mem.get('content', '').lower()
            score = 0
            # 英文单词匹配
            for word in english_words:
                if word in content:
                    score += len(word)
            # 中文 n-gram 匹配
            for gram in chinese_ngrams:
                if gram in content:
                    score += len(gram)  # 匹配的词越长，分值越高
            scored_mems.append((score, mem))
            
        # 先按得分降序，得分相同按创建时间降序
        scored_mems.sort(key=lambda x: (x[0], x[1].get('created_at', '')), reverse=True)
        
        selected_others = [mem for score, mem in scored_mems[:limit]]
        return status_mems + selected_others
    
    def get_all_memories(self) -> List[Dict[str, Any]]:
        return self.memories
    
    def get_memories_by_type(self, memory_type: str) -> List[Dict[str, Any]]:
        return [m for m in self.memories if m["type"] == memory_type]
    
    def _get_timestamp(self) -> str:
        from datetime import datetime
        return datetime.now().isoformat()

