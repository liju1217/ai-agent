# 📚 AI小说创作助手

基于阿里云DashScope & LangGraph的进阶级多Agent小说创作系统。

## ✨ 功能特性

### 🤖 多Agent协作系统
- **总控Agent** - 协调整个创作流程
- **世界观Agent** - 构建完整世界观设定
- **人物Agent** - 创作立体人物设定
- **情节Agent** - 生成三级情节大纲
- **写作Agent** - 创作小说正文
- **质检Agent** - 质量检查与一致性验证

### 🧠 防止灾难性遗忘
- **向量知识库** - 使用Chroma存储所有设定
- **一致性检查** - 实时验证设定一致性
- **版本管理** - 完整的版本控制

### 👤 Human-in-the-Loop
- **人工审核** - 可介入审核
- **反馈迭代** - 根据人类反馈修改
- **分支管理** - 支持多分支创作

## 🚀 快速开始

### 1. 安装依赖

```bash
cd novel_agent
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，并填入你的阿里云DashScope API密钥：

```bash
cp .env.example .env
```

编辑 `.env` 文件：

```
DASHSCOPE_API_KEY=你的API密钥
```

### 3. 运行系统

```bash
streamlit run app.py
```

然后在浏览器中打开显示的URL（通常是 http://localhost:8501）

## 📁 项目结构

```
novel_agent/
├── agents/
│   ├── __init__.py
│   ├── worldview_agent.py      # 世界观设定Agent
│   ├── character_agent.py    # 人物设定Agent
│   ├── plot_agent.py        # 情节规划Agent
│   ├── writing_agent.py       # 写作Agent
│   ├── quality_check_agent.py # 质量检查Agent
│   └── orchestrator_agent.py  # 总控Agent
├── knowledge_base/
│   ├── __init__.py
│   ├── vector_store.py      # 向量存储
│   └── project_manager.py    # 项目管理
├── utils/
│   ├── __init__.py
│   └── llm_factory.py       # LLM工厂
├── data/
│   ├── projects/             # 项目数据
│   ├── chroma_db/          # Chroma向量数据库
│   └── versions/           # 版本数据
├── app.py                   # Streamlit应用主文件
├── workflow.py               # LangGraph工作流
├── config.py                 # 配置文件
├── requirements.txt          # 依赖
└── README.md
```

## 🎯 使用指南

### 创建项目

1. 点击侧边栏「新建项目」
2. 填写项目名称和描述
3. 点击创建

### 创作流程

1. **设定世界观**
   - 描述想要的世界观
   - AI自动生成完整设定

2. **创建人物**
   - 描述人物特点
   - 生成立体人物设定

3. **规划情节**
   - 描述故事主题
   - 生成三级大纲

4. **开始写作**
   - 按大纲创作章节
   - 支持续写和润色

5. **质量检查**
   - AI自动检查
   - 支持人工审核

## 🤖 技术栈

- **LangGraph 0.2+ - 多Agent框架
- **LangChain** - LLM应用框架
- **Chroma** - 向量数据库
- **Streamlit** - Web界面
- **阿里云DashScope** - LLM API
  - qwen2-72b-instruct (推理规划)
  - qwen2-57b-a14b (写作润色)
  - qwen-long (长文本)
  - text-embedding-v2 (向量)

## 📝 注意事项

1. 确保API密钥请妥善保管
2. 首次运行会自动创建data目录
3. 所有项目数据存储在本地
4. 建议定期保存版本

## 🆘 常见问题

### API连接失败？
- 检查API密钥是否正确
- 检查网络连接
- 确认账户是否有额度

### Chroma数据库问题？
- 删除data/chroma_db目录
- 重启应用会自动重建

## 📄 许可证

本项目仅供学习和研究使用。
