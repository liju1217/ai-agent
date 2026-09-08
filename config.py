import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings

load_dotenv()


class Settings(BaseSettings):
    # 默认使用 Antigravity CLI + Google 账号 OAuth；切换为 dashscope 时才需要 API Key。
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "antigravity_cli")

    ANTIGRAVITY_CLI_COMMAND: str = os.getenv("ANTIGRAVITY_CLI_COMMAND", "agy")
    ANTIGRAVITY_CLI_TIMEOUT: int = int(os.getenv("ANTIGRAVITY_CLI_TIMEOUT", "600"))
    ANTIGRAVITY_CLI_WORKDIR: str = os.path.abspath(
        os.getenv("ANTIGRAVITY_CLI_WORKDIR", "./data/antigravity_cli_workspace")
    )
    ANTIGRAVITY_CLI_AGENT_DIR: str = os.path.abspath(
        os.path.expanduser(
            os.path.expandvars(
                os.getenv("ANTIGRAVITY_CLI_AGENT_DIR", "~/.gemini/config/agents")
            )
        )
    )
    ANTIGRAVITY_CLI_DIRECT_PROMPT_LIMIT: int = int(
        os.getenv("ANTIGRAVITY_CLI_DIRECT_PROMPT_LIMIT", "24000")
    )
    ANTIGRAVITY_MODEL_REASONING: str = os.getenv(
        "ANTIGRAVITY_MODEL_REASONING", "gemini-3.6-flash-high"
    )
    ANTIGRAVITY_MODEL_WRITING: str = os.getenv(
        "ANTIGRAVITY_MODEL_WRITING", "gemini-3.1-pro-high"
    )
    ANTIGRAVITY_MODEL_LONG_CONTEXT: str = os.getenv(
        "ANTIGRAVITY_MODEL_LONG_CONTEXT", "gemini-3.1-pro-high"
    )

    DASHSCOPE_API_KEY: str = os.getenv("DASHSCOPE_API_KEY", "")
    DASHSCOPE_BASE_URL: str = os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")

    MODEL_REASONING: str = os.getenv("MODEL_REASONING", "qwen2-72b-instruct")
    MODEL_WRITING: str = os.getenv("MODEL_WRITING", "qwen2-57b-a14b")
    MODEL_LONG_CONTEXT: str = os.getenv("MODEL_LONG_CONTEXT", "qwen-long")
    MODEL_EMBEDDING: str = os.getenv("MODEL_EMBEDDING", "text-embedding-v2")

    DATA_DIR: str = os.path.abspath(os.getenv("DATA_DIR", "./data"))
    PROJECTS_DIR: str = os.path.abspath(os.getenv("PROJECTS_DIR", "./data/projects"))
    MEMORIES_DIR: str = os.path.abspath(os.getenv("MEMORIES_DIR", "./data/memories"))

    class Config:
        env_file = ".env"


settings = Settings()
