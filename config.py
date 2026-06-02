import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings

load_dotenv()

class Settings(BaseSettings):
    DASHSCOPE_API_KEY: str = os.getenv("DASHSCOPE_API_KEY", "")
    
    MODEL_REASONING: str = os.getenv("MODEL_REASONING", "qwen2-72b-instruct")
    MODEL_WRITING: str = os.getenv("MODEL_WRITING", "qwen2-57b-a14b")
    MODEL_LONG_CONTEXT: str = os.getenv("MODEL_LONG_CONTEXT", "qwen-long")
    MODEL_EMBEDDING: str = os.getenv("MODEL_EMBEDDING", "text-embedding-v2")
    
    DATA_DIR: str = os.path.abspath(os.getenv("DATA_DIR", "./data"))
    CHROMA_DB_PATH: str = os.path.abspath(os.getenv("CHROMA_DB_PATH", "./data/chroma_db"))
    PROJECTS_DIR: str = os.path.abspath(os.getenv("PROJECTS_DIR", "./data/projects"))
    VERSIONS_DIR: str = os.path.abspath(os.getenv("VERSIONS_DIR", "./data/versions"))
    
    class Config:
        env_file = ".env"

settings = Settings()
