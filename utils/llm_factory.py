import os
from typing import Optional, List, Dict, Any
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_core.embeddings import Embeddings
from config import settings

try:
    from langchain_community.chat_models.tongyi import ChatTongyi
    from langchain_community.embeddings.tongyi import TongyiEmbeddings
except ImportError:
    print("正在安装所需的依赖...")
    import subprocess
    import sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "langchain-community"])
    from langchain_community.chat_models.tongyi import ChatTongyi
    from langchain_community.embeddings.tongyi import TongyiEmbeddings


class LLMFactory:
    _reasoning_llm = None
    _writing_llm = None
    _long_context_llm = None
    _embeddings = None
    
    @classmethod
    def get_reasoning_llm(cls, temperature: float = 0.7):
        if cls._reasoning_llm is None:
            cls._reasoning_llm = ChatTongyi(
                model=settings.MODEL_REASONING,
                temperature=temperature,
                api_key=settings.DASHSCOPE_API_KEY,
                max_tokens=4000
            )
        return cls._reasoning_llm
    
    @classmethod
    def get_writing_llm(cls, temperature: float = 0.8):
        if cls._writing_llm is None:
            cls._writing_llm = ChatTongyi(
                model=settings.MODEL_WRITING,
                temperature=temperature,
                api_key=settings.DASHSCOPE_API_KEY,
                max_tokens=8000
            )
        return cls._writing_llm
    
    @classmethod
    def get_long_context_llm(cls, temperature: float = 0.6):
        if cls._long_context_llm is None:
            cls._long_context_llm = ChatTongyi(
                model=settings.MODEL_LONG_CONTEXT,
                temperature=temperature,
                api_key=settings.DASHSCOPE_API_KEY,
                max_tokens=30000
            )
        return cls._long_context_llm
    
    @classmethod
    def get_embeddings(cls) -> Embeddings:
        if cls._embeddings is None:
            cls._embeddings = TongyiEmbeddings(
                model=settings.MODEL_EMBEDDING,
                api_key=settings.DASHSCOPE_API_KEY
            )
        return cls._embeddings
