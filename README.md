# Story Studio v3

一个基于 Streamlit 和多 Agent 编排的半自动长篇小说创作系统。

系统不追求“点一下自动写完整本书”，而是把作者真正需要控制的决策留在前面：设定、规则、剧情方向、章节规划和人工审核；AI 负责推演、扩写、检查，并在审核通过后更新连续性账本。

## 这次重设计解决了什么

- 从“生成大纲 → 直接写正文”改为“决策 → 规划 → 正文 → 审校 → 状态回写”。
- 章节支持三种规划模式：指令规划、三个方向卡、对话共创。
- 项目规则按 `outline / planning / writing / review` 作用域注入，不再把所有提示词混在一起。
- 正文完成后提取人物、地点、物品、关系、时间事件和开放故事线。
- 草稿状态与草稿记忆不会立即污染正式上下文，只有审核通过后才会整体晋升。
- 每章输出连续性、人物、节奏、兑现、文风五维质量评分。
- 旧项目在读取时自动补齐新字段，已有章节和待审批次继续可用。

详细设计映射见 [DESIGN.md](DESIGN.md)。

## Agent 架构

```text
OutlineAgent
  生成分卷结构和章节梗概，并读取项目档案与大纲规则。

StoryDesignAgent
  生成三个剧情方向卡；作为对话式剧情顾问分析选择及后果。

ChapterAgent
  把指令、方向卡或共创对话整理为场景级规划和七要素故事节点。

WritingAgent
  根据已确认规划、项目规则、前文和结构化连续性账本生成正文。

ConsistencyAgent
  完成一致性审校、五维评分和结构化状态提取。

OrchestratorAgent
  组装上下文，串联生成、重写、待审批次和状态晋升。
```

## 正式数据与草稿数据

```text
生成草稿
  ├─ 正文
  ├─ 一致性报告
  ├─ 草稿记忆
  └─ 草稿状态变更
       ├─ 实体
       ├─ 关系
       ├─ 时间事件
       ├─ 故事线索
       └─ 质量评分

人工审核通过
  └─ 章节、记忆和状态变更一起写入正式账本
```

因此，重写或废弃草稿不会留下脏状态。

## 使用流程

1. 新建项目，填写类型、基调、视角和目标字数。
2. 在“设定与规则”中维护世界观、主线、初始人物与作用域规则。
3. 在“故事线”中生成分卷大纲，并查看七要素故事节点。
4. 在“章节规划”中选择一种模式：
   - 指令规划：作者直接给出本章要求。
   - 方向卡：AI 推演三个不同方向，作者选择后再展开。
   - 对话共创：先与剧情顾问讨论因果和取舍，再整理成规划。
5. 在“正文与审校”中按已确认规划生成待审正文。
6. 查看一致性问题、状态变更预览和五维质量评分。
7. 重写、废弃、正常通过或带风险强制通过。
8. 通过后在“连续性账本”查看实体、关系、时间线、故事线索和正式记忆。

## 项目结构

```text
novel_writing_agent_v2/
├── agents/
│   ├── outline_agent.py
│   ├── story_design_agent.py
│   ├── chapter_agent.py
│   ├── writing_agent.py
│   ├── consistency_agent.py
│   └── orchestrator_agent.py
├── knowledge_base/
│   ├── project_manager.py
│   ├── memory_manager.py
│   └── rule_engine.py
├── utils/
│   ├── json_utils.py
│   ├── llm_factory.py
│   └── llm_providers.py
├── tests/
│   ├── test_llm_providers.py
│   └── test_story_workflow.py
├── app.py
├── config.py
├── DESIGN.md
└── requirements.txt
```

## 安装与配置

建议使用 Python 3.10+。

```bash
pip install -r requirements.txt
```

默认后端是 **Antigravity CLI（`agy`）+ Google 账号 OAuth**，项目不需要 Gemini API Key，也不会保存 Google 密码。

> Google 已于 2026 年 6 月 18 日停止为个人版、Google AI Pro 和 Ultra 提供 Gemini CLI 请求服务。已安装的 `gemini` 命令无法通过升级恢复消费者账号登录；需要迁移到 Google 官方 Antigravity CLI。公告：<https://developers.googleblog.com/en/an-important-update-transitioning-gemini-cli-to-antigravity-cli/>

Antigravity 桌面 IDE 的 `antigravity` 命令不等于 `agy`。请在 PowerShell 中单独安装 CLI：

```powershell
irm https://antigravity.google/cli/install.ps1 | iex
```

然后在 PowerShell 中进行一次交互式登录：

```powershell
agy
```

如果安装完成后当前终端仍提示找不到 `agy`，可重开 PowerShell，或直接运行：

```powershell
& "$env:LOCALAPPDATA\agy\bin\agy.exe"
```

Story Studio 会自动探测这个 Windows 默认安装路径，因此其模型调用不依赖当前终端是否已刷新 PATH。

选择 `Google OAuth`，并使用开通了 Google AI Pro 的个人账号授权。登录凭据由 Antigravity CLI 存放在操作系统安全凭据库，之后 Story Studio 会调用官方 `--print` 无界面模式。安装与登录说明：<https://antigravity.google/docs/cli-getting-started>。

Google AI Pro 在 Antigravity 中使用动态配额：额度每 5 小时刷新，直到达到周限制，并非原 Gemini CLI 的固定 1,500 次/日。若不希望配额用完后消耗额外 AI Credits，请在 `agy` 的 `/config` 中把 `AI Credit Overages` 设为 `Never`。计划说明：<https://antigravity.google/docs/plans>。

复制 `.env.example` 为 `.env`，默认配置如下：

```env
LLM_PROVIDER=antigravity_cli
ANTIGRAVITY_CLI_COMMAND=agy
ANTIGRAVITY_CLI_AGENT_DIR=~/.gemini/config/agents
ANTIGRAVITY_MODEL_REASONING=gemini-3.6-flash-high
ANTIGRAVITY_MODEL_WRITING=gemini-3.1-pro-high
ANTIGRAVITY_MODEL_LONG_CONTEXT=gemini-3.1-pro-high
```

模型值必须使用 `agy models` 输出的稳定 ID，不能填写界面显示名。默认采用“规划/审核用 Flash High、正文/长上下文用 Pro High”的平衡配置，以减少 Pro 配额消耗；追求最高规划质量时可把 `ANTIGRAVITY_MODEL_REASONING` 改为 `gemini-3.1-pro-high`。

每次请求都会在 `~/.gemini/config/agents/` 中创建一个名称唯一的临时无工具 Agent，把完整小说上下文放进其系统提示，调用结束后立即删除。这样既避开 Windows 命令行长度上限，也不需要让模型读取项目文件或运行命令。若该目录不可写，短提示词会直接传给 `agy --print`；超过 `ANTIGRAVITY_CLI_DIRECT_PROMPT_LIMIT` 时则明确报错，不会静默截断。CLI 仍在独立的 `data/antigravity_cli_workspace/` 空目录运行，项目不会启用跳过权限确认的危险参数。

旧 `.env` 中若存在 `LLM_PROVIDER=gemini_cli`，工厂层会自动映射到 `antigravity_cli`，但建议更新为新名称。

如需临时切换回原来的 DashScope API，可修改 `.env`：

```env
LLM_PROVIDER=dashscope
DASHSCOPE_API_KEY=your_dashscope_api_key
MODEL_REASONING=qwen2-72b-instruct
MODEL_WRITING=qwen2-57b-a14b
MODEL_LONG_CONTEXT=qwen-long
```

两种后端不会自动互相兜底，避免 Antigravity 额度用完后在不知情的情况下消耗 API 余额。

## 运行

```bash
streamlit run app.py
```

默认地址通常为 `http://localhost:8501`。

## 测试

```bash
python -m unittest discover -s tests -v
```

## 本地数据

- `data/projects/`：项目、规则、大纲、规划、正式章节、待审批次和连续性账本。
- `data/memories/`：审核后晋升的正式记忆。
- `data/exports/`：审核通过后的章节和分卷大纲。

`.env` 和本地创作数据不应提交到公开仓库。
