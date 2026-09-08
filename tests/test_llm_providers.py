import json
import os
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from config import settings
from utils.llm_factory import LLMFactory
from utils.llm_providers import AntigravityCLIProvider, LLMCallError


class AntigravityCLIProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workdir = os.path.join(self.temp_dir.name, "work")
        self.agent_dir = os.path.join(self.temp_dir.name, "global-agents")

    def tearDown(self):
        self.temp_dir.cleanup()

    @patch("utils.llm_providers.subprocess.run")
    @patch("utils.llm_providers.shutil.which", return_value=r"C:\Tools\agy.exe")
    def test_prompt_uses_ephemeral_agent_and_json_output(
        self,
        _mock_which,
        mock_run,
    ):
        captured = {}

        def fake_run(command, **kwargs):
            agent_name = command[command.index("--agent") + 1]
            agent_path = os.path.join(self.agent_dir, agent_name, "agent.md")
            with open(agent_path, encoding="utf-8") as agent_file:
                captured["agent_document"] = agent_file.read()
            captured["command"] = command
            captured["options"] = kwargs
            return subprocess.CompletedProcess(
                args=command,
                returncode=0,
                stdout=json.dumps(
                    {
                        "conversation_id": "test-conversation",
                        "status": "SUCCESS",
                        "response": "生成结果\n",
                        "usage": {"total_tokens": 42},
                    },
                    ensure_ascii=False,
                ),
                stderr="",
            )

        mock_run.side_effect = fake_run
        provider = AntigravityCLIProvider(
            workdir=self.workdir,
            agent_dir=self.agent_dir,
        )

        with patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY": "must-not-be-used",
                "GOOGLE_API_KEY": "must-not-be-used",
                "GOOGLE_GENAI_USE_VERTEXAI": "true",
            },
        ):
            result = provider.call(
                "gemini-3.1-pro-high",
                "用户的长篇提示",
                "系统写作规则",
            )

        self.assertEqual(result, "生成结果")
        command = captured["command"]
        options = captured["options"]
        document = captured["agent_document"]

        self.assertIn("--agent", command)
        self.assertIn("--output-format", command)
        self.assertEqual(command[command.index("--output-format") + 1], "json")
        self.assertIn("--print", command)
        self.assertEqual(
            command[command.index("--print") + 1],
            AntigravityCLIProvider._launcher_prompt,
        )
        self.assertNotIn("用户的长篇提示", " ".join(command))
        self.assertIn("用户的长篇提示", document)
        self.assertIn("系统写作规则", document)
        self.assertIn("tools: []", document)
        self.assertIn("commandExecutionPolicy: off", document)
        self.assertEqual(options["stdin"], subprocess.DEVNULL)
        self.assertNotIn("input", options)
        self.assertNotIn("GEMINI_API_KEY", options["env"])
        self.assertNotIn("GOOGLE_API_KEY", options["env"])
        self.assertNotIn("GOOGLE_GENAI_USE_VERTEXAI", options["env"])
        self.assertEqual(options["env"]["AGY_CLI_HIDE_ACCOUNT_INFO"], "true")
        self.assertEqual(os.listdir(self.agent_dir), [])

    @patch("utils.llm_providers.subprocess.run")
    @patch("utils.llm_providers.shutil.which", return_value=r"C:\Tools\agy.exe")
    def test_short_prompt_falls_back_to_direct_print_when_agent_dir_is_unwritable(
        self,
        _mock_which,
        mock_run,
    ):
        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps({"status": "SUCCESS", "response": "ok"}),
            stderr="",
        )
        provider = AntigravityCLIProvider(
            workdir=self.workdir,
            agent_dir=self.agent_dir,
            direct_prompt_limit=10000,
        )

        with patch.object(provider, "_create_runtime_agent", side_effect=OSError("denied")):
            result = provider.call("gemini-3.6-flash-high", "短提示", "短规则")

        self.assertEqual(result, "ok")
        command = mock_run.call_args.args[0]
        self.assertNotIn("--agent", command)
        direct_prompt = command[command.index("--print") + 1]
        self.assertIn("短提示", direct_prompt)
        self.assertIn("短规则", direct_prompt)

    @patch("utils.llm_providers.subprocess.run")
    @patch("utils.llm_providers.shutil.which", return_value=r"C:\Tools\agy.exe")
    def test_long_prompt_is_not_silently_truncated_when_agent_dir_is_unwritable(
        self,
        _mock_which,
        mock_run,
    ):
        provider = AntigravityCLIProvider(
            workdir=self.workdir,
            agent_dir=self.agent_dir,
            direct_prompt_limit=10,
        )

        with patch.object(provider, "_create_runtime_agent", side_effect=OSError("denied")):
            with self.assertRaisesRegex(LLMCallError, "安全传参上限"):
                provider.call("gemini-3.1-pro-high", "这是一段明显超过限制的提示")

        mock_run.assert_not_called()

    @patch("utils.llm_providers.shutil.which", return_value=None)
    def test_missing_cli_returns_actionable_error(self, _mock_which):
        provider = AntigravityCLIProvider(
            command="definitely-missing-agy",
            workdir=self.workdir,
            agent_dir=self.agent_dir,
        )

        with self.assertRaisesRegex(LLMCallError, "install.ps1"):
            provider.call("gemini-3.1-pro-high", "测试")

    @unittest.skipUnless(os.name == "nt", "Windows 默认安装目录测试")
    @patch("utils.llm_providers.shutil.which", return_value=None)
    def test_windows_default_install_path_is_used_when_path_is_stale(self, _mock_which):
        expected = os.path.join(
            os.environ["LOCALAPPDATA"],
            "agy",
            "bin",
            "agy.exe",
        )
        provider = AntigravityCLIProvider(
            workdir=self.workdir,
            agent_dir=self.agent_dir,
        )

        with patch("utils.llm_providers.os.path.isfile", side_effect=lambda path: path == expected):
            self.assertEqual(provider._resolve_command(), os.path.abspath(expected))

    @patch("utils.llm_providers.subprocess.run")
    @patch("utils.llm_providers.shutil.which", return_value=r"C:\Tools\agy.exe")
    def test_authentication_failure_points_to_google_login(self, _mock_which, mock_run):
        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=1,
            stdout="",
            stderr="Authentication required. Please sign in.",
        )
        provider = AntigravityCLIProvider(
            workdir=self.workdir,
            agent_dir=self.agent_dir,
        )

        with self.assertRaisesRegex(LLMCallError, "Google 账号登录"):
            provider.call("gemini-3.1-pro-high", "测试")

        self.assertEqual(os.listdir(self.agent_dir), [])

    def test_legacy_gemini_error_explains_required_migration(self):
        error = AntigravityCLIProvider._error_from_process(
            1,
            "",
            "UNSUPPORTED_CLIENT: This client is no longer supported for Gemini Code Assist for individuals.",
        )
        self.assertIn("Antigravity CLI", str(error))
        self.assertFalse(error.retryable)


class LLMFactoryTests(unittest.TestCase):
    def test_antigravity_provider_uses_antigravity_model_mapping(self):
        original = (
            settings.ANTIGRAVITY_MODEL_REASONING,
            settings.ANTIGRAVITY_MODEL_WRITING,
            settings.ANTIGRAVITY_MODEL_LONG_CONTEXT,
        )
        settings.ANTIGRAVITY_MODEL_REASONING = "gemini-3.6-flash-high"
        settings.ANTIGRAVITY_MODEL_WRITING = "gemini-3.1-pro-high"
        settings.ANTIGRAVITY_MODEL_LONG_CONTEXT = "gemini-3.1-pro-low"
        try:
            factory = LLMFactory("antigravity_cli")
            factory.provider.call = Mock(return_value="ok")

            self.assertEqual(factory.call_long_context("prompt", "system"), "ok")
            factory.provider.call.assert_called_once_with(
                "gemini-3.1-pro-low", "prompt", "system"
            )
        finally:
            (
                settings.ANTIGRAVITY_MODEL_REASONING,
                settings.ANTIGRAVITY_MODEL_WRITING,
                settings.ANTIGRAVITY_MODEL_LONG_CONTEXT,
            ) = original

    def test_legacy_gemini_provider_name_migrates_to_antigravity(self):
        factory = LLMFactory("gemini_cli")
        self.assertEqual(factory.provider_name, "antigravity_cli")
        self.assertIsInstance(factory.provider, AntigravityCLIProvider)


if __name__ == "__main__":
    unittest.main()
