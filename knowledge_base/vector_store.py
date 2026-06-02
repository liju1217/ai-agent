import os
import json
from typing import List, Dict, Any, Optional
from langchain_chroma import Chroma
from langchain_core.documents import Document
from config import settings
from utils.llm_factory import LLMFactory


class NovelKnowledgeBase:
    def __init__(self, project_id: str):
        self.project_id = project_id
        self.embeddings = LLMFactory.get_embeddings()
        self.collection_name = f"novel_{project_id}"
        self.db_path = os.path.join(settings.CHROMA_DB_PATH, project_id)
        
        os.makedirs(self.db_path, exist_ok=True)
        
        self.vector_db = Chroma(
            collection_name=self.collection_name,
            embedding_function=self.embeddings,
            persist_directory=self.db_path
        )
    
    def add_document(self, content: str, metadata: Dict[str, Any]):
        doc = Document(page_content=content, metadata=metadata)
        self.vector_db.add_documents([doc])
    
    def add_documents(self, documents: List[Dict[str, Any]]):
        docs = []
        for doc_data in documents:
            content = doc_data.get("content", "")
            metadata = doc_data.get("metadata", {})
            docs.append(Document(page_content=content, metadata=metadata))
        self.vector_db.add_documents(docs)
    
    def similarity_search(self, query: str, k: int = 5) -> List[Document]:
        return self.vector_db.similarity_search(query, k=k)
    
    def similarity_search_with_score(self, query: str, k: int = 5):
        return self.vector_db.similarity_search_with_score(query, k=k)
    
    def clear(self):
        self.vector_db.delete_collection()
        self.vector_db = Chroma(
            collection_name=self.collection_name,
            embedding_function=self.embeddings,
            persist_directory=self.db_path
        )
