# Novel Writing Agent v2

一个基于 Streamlit 和多 Agent 编排的半自动长篇小说创作工作台。

项目目标不是完全无人值守地“自动完本”，而是帮助作者完成长篇创作中的高频流程：分卷大纲、章节规划、正文生成、一致性检查、动态记忆、人工审核和单章重写。

## 核心能力

- 分卷大纲生成：根据主题、世界观、人物设定生成卷级结构和章节梗概。
- 单章创作：生成下一章或指定章节的待审草稿。
- 三章连写：连续生成三章，并在写下一章时读取前一章草稿和草稿记忆，增强剧情连贯性。
- 待审批次：新生成内容先进入 `review_batches`，审核通过后才晋升为正式章节。
- 草稿记忆：草稿阶段提取的记忆先暂存，审核通过后再写入正式记忆库。
- 软门禁：一致性检查按 `critical / warning / note` 分级；严重问题默认建议修订，但允许强制通过。
- 单章重写：审核按三章一组，重写按单章执行；重写前会把上一版草稿备份到 `draft_history`。
- 本地持久化：项目、章节、记忆和导出文件保存在本地 `data/` 目录。

## Agent 架构

```text
OutlineAgent
  负责生成分卷大纲、核心冲突和章节梗概。

ChapterAgent
  负责把章节梗概扩展成详细章节计划。

WritingAgent
  负责根据章节计划、前文、记忆和知识库生成正文。

ConsistencyAgent
  负责一致性检查、章节摘要和记忆提取。

OrchestratorAgent
  负责串联大纲、写作、检查、草稿批次、重写和审核晋升。
```

## 创作流程

1. 新建小说项目。
2. 填写世界观、整体大纲、主要人物等知识库设定。
3. 生成第一卷或后续分卷大纲。
4. 选择“写新章节”或“批量创作三章”。
5. 系统生成待审草稿，并产出：
   - 正文
   - 章节摘要
   - 一致性检查报告
   - 修改建议
   - 草稿记忆
6. 作者在待审批次中审核内容。
7. 如有问题，按单章重写。
8. 审核通过或强制通过后，章节晋升到正式章节，草稿记忆晋升到正式记忆库。

## 项目结构

```text
novel_writing_agent_v2/
├── agents/
│   ├── outline_agent.py
│   ├── chapter_agent.py
│   ├── writing_agent.py
│   ├── consistency_agent.py
│   └── orchestrator_agent.py
├── knowledge_base/
│   ├── project_manager.py
│   └── memory_manager.py
├── utils/
│   └── llm_factory.py
├── .streamlit/
│   └── config.toml
├── app.py
├── config.py
├── requirements.txt
├── .env.example
└── README.md
```

## 安装

建议使用 Python 3.10+。

```bash
pip install -r requirements.txt
```

## 配置

复制环境变量示例文件：

```bash
cp .env.example .env
```

填写 DashScope API Key：

```env
DASHSCOPE_API_KEY=your_dashscope_api_key
```

可选模型配置：

```env
MODEL_REASONING=qwen2-72b-instruct
MODEL_WRITING=qwen2-57b-a14b
MODEL_LONG_CONTEXT=qwen-long
MODEL_EMBEDDING=text-embedding-v2
```

注意：`.env` 包含密钥，不应提交到 Git。仓库中的 `.gitignore` 已排除 `.env`。

## 运行

```bash
streamlit run app.py
```

默认访问地址通常是：

```text
http://localhost:8501
```

## 数据说明

运行时数据默认写入本地 `data/` 目录：

- `data/projects/`：项目、正式章节、待审批次、审核记录。
- `data/memories/`：正式记忆库。
- `data/exports/`：审核通过后的章节和大纲导出。

这些内容属于本地创作数据，默认不会提交到 Git。

## 当前状态

已实现第一版半自动长篇创作闭环：

- 旧章节自动视为 `approved`。
- 新章节进入 `review_batches`。
- 三章连写读取批次内草稿记忆。
- 审核通过后晋升正式章节和正式记忆。
- 支持单章草稿重写与 `draft_history` 备份。
- 支持软门禁和强制通过。

## 许可证

本项目仅供学习、研究和个人创作工作流实验使用。
