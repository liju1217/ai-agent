import time
from functools import wraps
from typing import Optional

import requests

from config import settings
from .llm_providers import AntigravityCLIProvider, DashScopeProvider, LLMCallError


def retry_llm_call(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        max_retries = 3
        for attempt in range(max_retries):
            try:
                return func(*args, **kwargs)
            except LLMCallError as exc:
                if not exc.retryable or attempt == max_retries - 1:
                    raise
                print(f"LLM 调用失败：{exc}，正在进行第 {attempt + 1} 次重试……")
                time.sleep(3)
            except requests.RequestException as exc:
                if attempt == max_retries - 1:
                    raise LLMCallError(f"LLM 网络请求失败：{exc}", retryable=True) from exc
                print(f"LLM 网络请求失败：{exc}，正在进行第 {attempt + 1} 次重试……")
                time.sleep(3)

    return wrapper


# 兼容旧代码中可能存在的装饰器导入。
retry_api_call = retry_llm_call


class LLMFactory:
    """为创作 Agent 提供统一模型入口，并按配置选择账号登录或 API 后端。"""

    PROVIDER_ALIASES = {
        "antigravity": "antigravity_cli",
        "antigravity-cli": "antigravity_cli",
        "antigravity_cli": "antigravity_cli",
        "agy": "antigravity_cli",
        # Google 已停止 Gemini CLI 的消费者账号服务；旧配置自动迁移到 agy。
        "gemini": "antigravity_cli",
        "gemini-cli": "antigravity_cli",
        "gemini_cli": "antigravity_cli",
        "dashscope": "dashscope",
        "qwen": "dashscope",
    }

    def __init__(self, provider_name: Optional[str] = None):
        raw_name = (provider_name or settings.LLM_PROVIDER or "antigravity_cli").strip().lower()
        self.provider_name = self.PROVIDER_ALIASES.get(raw_name, raw_name)
        if self.provider_name == "antigravity_cli":
            self.provider = AntigravityCLIProvider()
        elif self.provider_name == "dashscope":
            self.provider = DashScopeProvider()
        else:
            supported = ", ".join(sorted({"antigravity_cli", "dashscope"}))
            raise ValueError(f"不支持的 LLM_PROVIDER：{raw_name}。可选值：{supported}")

    def _model_for(self, purpose: str) -> str:
        if self.provider_name == "antigravity_cli":
            models = {
                "reasoning": settings.ANTIGRAVITY_MODEL_REASONING,
                "writing": settings.ANTIGRAVITY_MODEL_WRITING,
                "long_context": settings.ANTIGRAVITY_MODEL_LONG_CONTEXT,
            }
        else:
            models = {
                "reasoning": settings.MODEL_REASONING,
                "writing": settings.MODEL_WRITING,
                "long_context": settings.MODEL_LONG_CONTEXT,
            }
        return models[purpose]

    def get_status(self):
        return self.provider.get_status()

    def _call(self, purpose: str, prompt: str, system_prompt: Optional[str]) -> str:
        return self.provider.call(self._model_for(purpose), prompt, system_prompt)

    @retry_llm_call
    def call_reasoning(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        return self._call("reasoning", prompt, system_prompt)

    @retry_llm_call
    def call_writing(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        return self._call("writing", prompt, system_prompt)

    @retry_llm_call
    def call_long_context(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        return self._call("long_context", prompt, system_prompt)
