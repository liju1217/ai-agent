# Story Studio v3 设计说明

## 设计来源与取舍

本次重设计参考了 B 站视频《为了让AI写好小说，我又爆肝了，硬核辅助工具大更新》展示的产品思路：创作卡片、多模式章节规划、规则中心、正文后的动态状态、时间线、关系与剧情评估。

参考链接：<https://www.bilibili.com/video/BV1bNLx6fEwf/>

本项目没有照搬视频界面或追求一次性复刻全部功能，而是把最能改善现有 Agent 质量的机制落到当前 Python + Streamlit 架构中。

## 从视频概念到当前实现

| 视频中的设计概念 | 当前实现 | 数据落点 |
|---|---|---|
| 设定卡片与项目创建流程 | `project_profile` + 世界观/主线/人物表单 | 项目 JSON |
| 全局与局部写作规则 | 作用域规则中心、优先级、启停 | `rules` |
| 抽卡式剧情选择 | 每章三个 `direction_cards`，人工选择后才规划 | `direction_cards` / `selected_directions` |
| 对话式共创 | `StoryDesignAgent` 剧情顾问，多轮记录后整理规划 | `planning_sessions` |
| 指令、抽卡、对话三模式 | `ChapterAgent.planning_mode` | `chapter_outlines` |
| 故事线七要素 | desire / obstacle / action / turn / result / hook / state_changes | `story_beats` |
| 角色、物品、地点等动态状态 | 章节完成后结构化提取，审核后合并 | `entities` |
| 人物关系变化 | 成对关系及章节历史 | `relationships` |
| 世界时间与人物位置 | 章节时间事件 | `timeline` |
| 伏笔与支线追踪 | 开放、推进、回收三种状态 | `story_threads` |
| 章节评估 | 连续性、人物、节奏、兑现、文风五维评分 | `quality_reports` |
| 人工审核门 | 草稿正文、记忆和状态变更整体晋升 | `review_batches` |

## 核心状态机

```text
foundation
    ↓ 保存设定
outline
    ↓ 生成分卷大纲
planning
    ↓ 确认章节规划
drafting
    ↓ 生成正文与检查
review
    ├─ 重写 → review
    ├─ 废弃 → planning
    └─ 通过 → planning（下一章）
```

状态机主要用于告诉作者“现在最值得做什么”，不用于锁死页面操作。

## 为什么状态只在审核后回写

如果 AI 写出一版错误草稿，就立即把“角色死亡”“物品丢失”等信息写进正式记忆，后续重写也很难彻底清理。这是长篇 Agent 常见的上下文污染问题。

因此本项目把以下内容都放在批次内暂存：

- 草稿正文；
- 一致性检查；
- 草稿记忆；
- 实体状态变化；
- 关系变化；
- 时间事件；
- 故事线推进；
- 质量评分。

审核通过时，这些信息使用同一个批次一起晋升。废弃批次时，不会影响正式账本。

## 上下文组装策略

写作时不会把整个项目 JSON 塞给模型，而是组装一个小型上下文包：

1. 当前章选择的剧情方向；
2. 当前章附近的故事节点；
3. 未回收故事线；
4. 最近实体状态；
5. 最近关系变化；
6. 最近时间事件；
7. 批量模式内前面草稿的状态变化；
8. 当前作用域的启用规则。

这比单纯截取前文更容易维持人物位置、物品归属和伏笔状态。

## 模型接入策略

所有创作 Agent 仍只依赖统一的 `LLMFactory`，但底层拆成可切换 Provider：

- 默认 `AntigravityCLIProvider`：调用 Google 官方 `agy`，复用操作系统安全凭据库中的 Google 账号 OAuth 登录，不要求项目保存 API Key；
- 可选 `DashScopeProvider`：保留原 OpenAI 兼容接口，只有显式设置 `LLM_PROVIDER=dashscope` 时启用；
- 不做自动后端降级，避免账号额度耗尽后静默产生 API 费用；
- 每次调用创建名称唯一的全局临时自定义 Agent，将完整提示词写入其系统提示，调用完成后立即清理，从而绕开 Windows 命令行长度限制；
- 临时 Agent 显式设置 `tools: []`、禁用 MCP 与命令执行；每次调用仍使用独立的无界面会话和专用空工作目录，连续性来自项目账本而不是 CLI 隐式聊天历史；
- 临时 Agent 目录不可写时，仅对安全长度内的提示词使用 `agy --print` 直接传参；长提示词明确失败，不做静默截断；
- 不使用 `--dangerously-skip-permissions`，避免模型在后台获得自动工具权限；
- 同一进程内串行化 Antigravity CLI 调用，避免多个 Agent 同时争用登录态和瞬时配额；
- 旧 `gemini_cli` Provider 名只作为配置兼容别名，实际自动迁移到 `antigravity_cli`。

这里的“免 API”是指项目不直接持有 API Key，也不按项目中的 API Key 计费；Antigravity CLI 仍需联网访问 Google 服务，并受 Google AI Pro 的动态配额与周限制约束。额外 AI Credits 是否用于超额调用由用户在 `agy` 设置中控制。

## 兼容性

`ProjectManager._normalize_project()` 会在读取旧项目时补齐 v3 字段：

- 不改写已有正文；
- 旧正式章节仍视为 `approved`；
- 旧待审批次补充空的 `state_updates`；
- 根据现有待审数据和章节推断当前工作阶段。

## 当前边界

- 关系与时间线目前使用表格呈现，没有引入图数据库或可拖拽画布。
- 质量评分来自模型审校，属于辅助信号，不是客观分数。
- 规则由作者维护；系统不会自动把第三方“热门规则”写入项目。
- 批量三章仍保留，但关键章节推荐使用单章规划与审核闭环。
