from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from typing import Any, Dict, Optional

import requests

from config import settings


class LLMCallError(Exception):
    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


class DashScopeProvider:
    name = "dashscope"

    def __init__(self) -> None:
        self.api_key = settings.DASHSCOPE_API_KEY
        self.base_url = settings.DASHSCOPE_BASE_URL.rstrip("/")
        self.chat_url = f"{self.base_url}/chat/completions"

    @staticmethod
    def _messages(prompt: str, system_prompt: Optional[str] = None) -> list[dict[str, str]]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return messages

    @staticmethod
    def _raise_for_http_error(response: requests.Response, model: str) -> None:
        request_id = response.headers.get("x-request-id") or response.headers.get("X-Request-Id")
        code = None
        message = response.text
        try:
            payload = response.json()
            error = payload.get("error") or payload
            code = error.get("code")
            message = error.get("message") or message
            request_id = payload.get("request_id") or request_id
        except (AttributeError, ValueError):
            pass

        retryable = response.status_code in (408, 429) or response.status_code >= 500
        raise LLMCallError(
            "DashScope 调用失败: "
            f"model={model}; status_code={response.status_code}; code={code}; "
            f"request_id={request_id}; message={message}",
            retryable=retryable,
        )

    @staticmethod
    def _read_stream_response(response: requests.Response, model: str) -> str:
        chunks = []
        for raw_line in response.iter_lines(decode_unicode=True):
            if not raw_line:
                continue
            line = raw_line.strip()
            if line.startswith("data:"):
                line = line[len("data:"):].strip()
            if line == "[DONE]":
                break

            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue

            error = payload.get("error")
            if error:
                raise LLMCallError(
                    "DashScope 调用失败: "
                    f"model={model}; code={error.get('code')}; message={error.get('message')}",
                    retryable=False,
                )

            choices = payload.get("choices") or []
            if not choices:
                continue
            choice = choices[0] or {}
            delta = choice.get("delta") or {}
            message = choice.get("message") or {}
            content = delta.get("content") or message.get("content")
            if content:
                chunks.append(content)

        text = "".join(chunks)
        if not text:
            raise LLMCallError(f"DashScope 调用失败: model={model}; 流式响应为空", retryable=True)
        return text

    def call(self, model: str, prompt: str, system_prompt: Optional[str] = None) -> str:
        if not self.api_key:
            raise LLMCallError(
                "当前模型后端为 DashScope，但未配置 DASHSCOPE_API_KEY。",
                retryable=False,
            )

        response = requests.post(
            self.chat_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": self._messages(prompt, system_prompt),
                "stream": True,
            },
            stream=True,
            timeout=(10, 600),
        )
        if response.status_code != 200:
            self._raise_for_http_error(response, model)
        return self._read_stream_response(response, model)

    def get_status(self) -> Dict[str, Any]:
        available = bool(self.api_key)
        return {
            "provider": self.name,
            "available": available,
            "label": "DashScope API",
            "message": "API Key 已配置" if available else "尚未配置 DASHSCOPE_API_KEY",
        }


class AntigravityCLIProvider:
    name = "antigravity_cli"
    _call_lock = threading.Lock()
    _ansi_escape = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07]*(?:\x07|\x1b\\))")
    _runtime_agent_prefix = "story-studio-runtime-"
    _runtime_agent_marker = ".story-studio-managed"
    _runtime_agent_max_age = 3600
    _launcher_prompt = "执行自定义系统提示中的 Story Studio 任务。只返回最终结果，不要解释。"

    def __init__(
        self,
        command: Optional[str] = None,
        timeout: Optional[int] = None,
        workdir: Optional[str] = None,
        agent_dir: Optional[str] = None,
        direct_prompt_limit: Optional[int] = None,
    ) -> None:
        self.command = command or settings.ANTIGRAVITY_CLI_COMMAND
        self.timeout = timeout or settings.ANTIGRAVITY_CLI_TIMEOUT
        self.workdir = os.path.abspath(workdir or settings.ANTIGRAVITY_CLI_WORKDIR)
        configured_agent_dir = agent_dir or settings.ANTIGRAVITY_CLI_AGENT_DIR
        self.agent_dir = os.path.abspath(
            os.path.expanduser(os.path.expandvars(configured_agent_dir))
        )
        self.direct_prompt_limit = (
            direct_prompt_limit
            if direct_prompt_limit is not None
            else settings.ANTIGRAVITY_CLI_DIRECT_PROMPT_LIMIT
        )

    def _resolve_command(self) -> Optional[str]:
        configured = os.path.expanduser(os.path.expandvars(self.command.strip()))
        if not configured:
            return None
        if os.path.isfile(configured):
            return os.path.abspath(configured)
        discovered = shutil.which(configured)
        if discovered:
            return discovered

        # 官方 Windows 安装器默认放到此处；新启动的应用也不应依赖 PATH 是否刷新成功。
        if os.name == "nt" and configured.lower() in {"agy", "agy.exe"}:
            local_app_data = os.environ.get("LOCALAPPDATA")
            if local_app_data:
                default_executable = os.path.join(local_app_data, "agy", "bin", "agy.exe")
                if os.path.isfile(default_executable):
                    return os.path.abspath(default_executable)
        return None

    @staticmethod
    def _compose_prompt(prompt: str, system_prompt: Optional[str]) -> str:
        sections = [
            "你正在作为 Story Studio 的纯文本生成后端工作。",
            "不要调用工具，不要创建工件，不要读取或修改本地文件；只返回本次请求所需的最终文本。",
        ]
        if system_prompt:
            sections.extend(["\n<system_instructions>", system_prompt, "</system_instructions>"])
        sections.extend(["\n<user_request>", prompt, "</user_request>"])
        return "\n".join(sections)

    @staticmethod
    def _runtime_agent_document(agent_name: str, composed_prompt: str) -> str:
        return f"""---
name: {agent_name}
description: Ephemeral text-only agent managed by Story Studio.
tools: []
mainAgent: true
subagent: false
model: inherit
commandExecutionPolicy: off
inheritMcp: false
mcpServers: []
skills: []
plugins: []
---

# Story Studio Runtime Instructions

{composed_prompt}
"""

    def _is_managed_runtime_dir(self, path: str) -> bool:
        absolute = os.path.realpath(os.path.abspath(path))
        root = os.path.realpath(self.agent_dir)
        return (
            os.path.normcase(os.path.dirname(absolute)) == os.path.normcase(root)
            and os.path.basename(absolute).startswith(self._runtime_agent_prefix)
            and os.path.isfile(os.path.join(absolute, self._runtime_agent_marker))
        )

    def _remove_runtime_agent(self, path: Optional[str]) -> None:
        if not path or not self._is_managed_runtime_dir(path):
            return
        shutil.rmtree(path, ignore_errors=True)

    def _cleanup_stale_agents(self) -> None:
        if not os.path.isdir(self.agent_dir):
            return
        now = time.time()
        try:
            entries = list(os.scandir(self.agent_dir))
        except OSError:
            return

        for entry in entries:
            if not entry.is_dir(follow_symlinks=False):
                continue
            if not entry.name.startswith(self._runtime_agent_prefix):
                continue
            marker = os.path.join(entry.path, self._runtime_agent_marker)
            try:
                is_stale = now - os.path.getmtime(marker) >= self._runtime_agent_max_age
            except OSError:
                continue
            if is_stale:
                self._remove_runtime_agent(entry.path)

    def _create_runtime_agent(self, composed_prompt: str) -> tuple[str, str]:
        os.makedirs(self.agent_dir, exist_ok=True)
        self._cleanup_stale_agents()

        agent_name = f"{self._runtime_agent_prefix}{uuid.uuid4().hex}"
        runtime_dir = os.path.join(self.agent_dir, agent_name)
        os.makedirs(runtime_dir, exist_ok=False)
        try:
            marker_path = os.path.join(runtime_dir, self._runtime_agent_marker)
            with open(marker_path, "x", encoding="utf-8", newline="\n") as marker_file:
                marker_file.write("managed by Story Studio\n")

            agent_path = os.path.join(runtime_dir, "agent.md")
            document = self._runtime_agent_document(agent_name, composed_prompt)
            with open(agent_path, "x", encoding="utf-8", newline="\n") as agent_file:
                agent_file.write(document)
        except OSError:
            self._remove_runtime_agent(runtime_dir)
            raise
        return agent_name, runtime_dir

    @classmethod
    def _parse_json_output(cls, stdout: str) -> Optional[Dict[str, Any]]:
        cleaned = cls._clean_output(stdout)
        if not cleaned:
            return None

        candidates = [cleaned]
        candidates.extend(
            line.strip()
            for line in reversed(cleaned.splitlines())
            if line.lstrip().startswith("{") and line.rstrip().endswith("}")
        )
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            candidates.append(cleaned[start : end + 1])

        for candidate in candidates:
            try:
                payload = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                return payload
        return None

    @staticmethod
    def _safe_error_text(stdout: str, stderr: str, limit: int = 1800) -> str:
        text = (stderr or stdout or "未知错误").strip().replace("\x00", "")
        return text[-limit:]

    @classmethod
    def _clean_output(cls, stdout: str) -> str:
        text = cls._ansi_escape.sub("", stdout or "")
        return text.replace("\x00", "").replace("\r\n", "\n").strip()

    @staticmethod
    def _error_from_process(returncode: int, stdout: str, stderr: str) -> LLMCallError:
        detail = AntigravityCLIProvider._safe_error_text(stdout, stderr)
        lowered = detail.lower()

        auth_markers = (
            "authenticate",
            "authentication",
            "credentials",
            "oauth",
            "sign in",
            "login",
            "not signed in",
            "account eligibility",
            "verification url",
        )
        quota_markers = (
            "quota",
            "rate limit",
            "too many requests",
            "resource exhausted",
            "credits exhausted",
            "429",
        )
        temporary_markers = ("timeout", "timed out", "temporarily", "unavailable", "503", "network")

        if "unsupported_client" in lowered or "no longer supported for gemini code assist" in lowered:
            return LLMCallError(
                "检测到已停用的 Gemini CLI 消费者登录。请安装并改用 Antigravity CLI（`agy`）。"
                f"\nCLI 信息：{detail}",
                retryable=False,
            )

        if any(marker in lowered for marker in auth_markers):
            return LLMCallError(
                "Antigravity CLI 尚未完成 Google 账号登录。请先在 PowerShell 中运行 `agy`，"
                "选择 Google OAuth，并使用你的 Google AI Pro 账号完成授权。"
                f"\nCLI 信息：{detail}",
                retryable=False,
            )
        if any(marker in lowered for marker in quota_markers):
            return LLMCallError(
                "Antigravity CLI 当前账号额度或频率已到限制，请稍后再试或在 CLI 中用 `/usage` 查看用量。"
                f"\nCLI 信息：{detail}",
                retryable=False,
            )
        return LLMCallError(
            f"Antigravity CLI 调用失败（退出码 {returncode}）：{detail}",
            retryable=any(marker in lowered for marker in temporary_markers),
        )

    def call(self, model: str, prompt: str, system_prompt: Optional[str] = None) -> str:
        executable = self._resolve_command()
        if not executable:
            ide_command = shutil.which("antigravity")
            detail = (
                "已检测到 Antigravity IDE，但它不包含 `agy` 命令；CLI 需要单独安装。"
                if ide_command
                else "尚未检测到 Antigravity CLI。"
            )
            raise LLMCallError(
                f"{detail}请在 PowerShell 中运行官方安装命令："
                "`irm https://antigravity.google/cli/install.ps1 | iex`，"
                "然后运行 `agy` 并用 Google AI Pro 账号登录。",
                retryable=False,
            )

        composed_prompt = self._compose_prompt(prompt, system_prompt)
        environment = os.environ.copy()
        # 防止残留 API/Vertex 环境变量干扰 Antigravity 的账号 OAuth 登录。
        environment.pop("GEMINI_API_KEY", None)
        environment.pop("GOOGLE_API_KEY", None)
        environment.pop("GOOGLE_GENAI_USE_VERTEXAI", None)
        environment["NO_COLOR"] = "1"
        environment["TERM"] = "dumb"
        environment["AGY_CLI_DISABLE_LATEX"] = "true"
        environment["AGY_CLI_HIDE_ACCOUNT_INFO"] = "true"

        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        runtime_agent_dir: Optional[str] = None
        try:
            with self._call_lock:
                os.makedirs(self.workdir, exist_ok=True)
                command = [
                    executable,
                    "--disable-slash-commands",
                    "--print-timeout",
                    f"{self.timeout}s",
                    "--model",
                    model,
                    "--output-format",
                    "json",
                ]

                try:
                    agent_name, runtime_agent_dir = self._create_runtime_agent(composed_prompt)
                except OSError as agent_error:
                    prompt_units = len(composed_prompt.encode("utf-16-le")) // 2
                    if prompt_units > self.direct_prompt_limit:
                        raise LLMCallError(
                            "无法写入 Antigravity 临时 Agent 目录，且本次提示词超过 Windows "
                            f"安全传参上限（{prompt_units} > {self.direct_prompt_limit} UTF-16 字符）。"
                            f"请检查目录写权限：{self.agent_dir}。原始错误：{agent_error}",
                            retryable=False,
                        ) from agent_error
                    command.extend(["--print", composed_prompt])
                else:
                    command.extend(
                        ["--agent", agent_name, "--print", self._launcher_prompt]
                    )

                try:
                    completed = subprocess.run(
                        command,
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=self.timeout,
                        cwd=self.workdir,
                        env=environment,
                        creationflags=creation_flags,
                        check=False,
                    )
                finally:
                    self._remove_runtime_agent(runtime_agent_dir)
        except subprocess.TimeoutExpired as exc:
            raise LLMCallError(
                f"Antigravity CLI 在 {self.timeout} 秒内未返回结果。",
                retryable=True,
            ) from exc
        except OSError as exc:
            raise LLMCallError(f"无法启动 Antigravity CLI：{exc}", retryable=False) from exc

        if completed.returncode != 0:
            raise self._error_from_process(completed.returncode, completed.stdout, completed.stderr)

        payload = self._parse_json_output(completed.stdout)
        if payload is not None:
            status = str(payload.get("status") or "").upper()
            if status and status != "SUCCESS":
                error_detail = str(payload.get("error") or payload.get("message") or status)
                stderr = "\n".join(part for part in (completed.stderr, error_detail) if part)
                raise self._error_from_process(1, completed.stdout, stderr)
            response_value = payload.get("response")
            response = response_value.strip() if isinstance(response_value, str) else ""
        else:
            # 兼容尚未提供结构化输出的旧版 CLI。
            response = self._clean_output(completed.stdout)

        if not response:
            detail = self._safe_error_text(completed.stdout, completed.stderr)
            raise LLMCallError(
                f"Antigravity CLI 返回成功，但正文输出为空。CLI 信息：{detail}",
                retryable=False,
            )
        return response

    def get_status(self) -> Dict[str, Any]:
        executable = self._resolve_command()
        available = bool(executable)
        return {
            "provider": self.name,
            "available": available,
            "label": "Antigravity CLI · Google 账号 OAuth",
            "command": executable or self.command,
            "message": (
                "agy 已安装；请确保已用 Google AI Pro 账号登录"
                if available
                else (
                    "已安装 Antigravity IDE，但还需单独安装 agy CLI"
                    if shutil.which("antigravity")
                    else "未检测到 agy CLI；请先安装并登录"
                )
            ),
        }


# 兼容可能直接导入旧类名的扩展；实际实现已经迁移到 Antigravity CLI。
GeminiCLIProvider = AntigravityCLIProvider
