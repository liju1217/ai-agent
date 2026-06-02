import streamlit as st
import json
import os
from dotenv import load_dotenv

from config import settings
from knowledge_base import ProjectManager, NovelKnowledgeBase
from agents import (
    WorldviewAgent,
    CharacterAgent,
    PlotAgent,
    WritingAgent,
    QualityCheckAgent
)
from workflow import NovelWritingWorkflow

load_dotenv()

st.set_page_config(
    page_title="AI小说创作助手 - 阿里云DashScope",
    page_icon="📚",
    layout="wide"
)

st.title("📚 AI小说创作助手")
st.markdown("基于阿里云DashScope & LangGraph的多Agent小说创作系统")


def init_session_state():
    if "current_project" not in st.session_state:
        st.session_state.current_project = None
    if "project_manager" not in st.session_state:
        st.session_state.project_manager = ProjectManager()
    if "workflow" not in st.session_state:
        st.session_state.workflow = NovelWritingWorkflow()


init_session_state()

with st.sidebar:
    st.header("项目管理")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("新建项目"):
            st.session_state.show_new_project = True
    with col2:
        if st.button("刷新列表"):
            st.rerun()
    
    if "show_new_project" in st.session_state and st.session_state.show_new_project:
        with st.form("new_project_form"):
            project_name = st.text_input("项目名称")
            project_desc = st.text_area("项目描述")
            submitted = st.form_submit_button("创建")
            if submitted and project_name:
                project = st.session_state.project_manager.create_project(
                    project_name, project_desc
                )
                st.session_state.current_project = project
                st.session_state.show_new_project = False
                st.success(f"项目 {project_name} 创建成功！")
                st.rerun()
    
    st.subheader("项目列表")
    projects = st.session_state.project_manager.list_projects()
    for project in projects:
        project_id = project["id"]
        project_name = project["name"]
        if st.button(
            f"📖 {project_name}",
            key=f"proj_{project_id}",
            use_container_width=True
        ):
            st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
            st.rerun()


if st.session_state.current_project:
    project = st.session_state.current_project
    project_id = project["id"]
    
    st.header(f"📖 {project['name']}")
    st.caption(project.get("description", ""))
    
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "📝 创作", "🌍 世界观", "👥 人物", "📋 大纲", "📚 章节", "⚙️ 管理"
    ])
    
    with tab1:
        st.subheader("AI创作助手")
        
        user_request = st.text_area(
            "描述你想要创作的内容",
            height=100,
            placeholder="例如：创建一个仙侠世界观的主角，或者继续写作下一章..."
        )
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🚀 开始创作", type="primary"):
                with st.spinner("AI正在思考和创作中..."):
                    result = st.session_state.workflow.run(
                        project_id,
                        user_request
                    )
                    
                    st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                    
                    st.success("创作完成！")
                    if "agent_results" in result:
                        for agent, res in result["agent_results"].items():
                            with st.expander(f"{agent} 结果"):
                                st.json(res)
        
        with col2:
            if st.button("💾 保存版本"):
                version = st.session_state.project_manager.save_version(project_id)
                st.success(f"版本 {version['version_number']} 保存成功！")
        
        st.divider()
        
        st.subheader("快捷操作")
        quick_col1, quick_col2, quick_col3, quick_col4 = st.columns(4)
        
        with quick_col1:
            if st.button("🎯 生成世界观"):
                with st.spinner("生成世界观..."):
                    agent = WorldviewAgent()
                    worldview = agent.generate_worldview(
                        user_request or "请生成一个完整的奇幻世界观",
                        project.get("worldview")
                    )
                    st.session_state.project_manager.update_project(
                        project_id, {"worldview": worldview}
                    )
                    st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                    st.success("世界观生成完成！")
        
        with quick_col2:
            if st.button("👤 生成人物"):
                with st.spinner("生成人物..."):
                    agent = CharacterAgent()
                    char = agent.generate_character(
                        user_request or "请生成一个主角",
                        project.get("worldview", {}),
                        project.get("characters", {})
                    )
                    chars = project.get("characters", {})
                    chars[char["id"]] = char
                    st.session_state.project_manager.update_project(
                        project_id, {"characters": chars}
                    )
                    st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                    st.success("人物生成完成！")
        
        with quick_col3:
            if st.button("📋 生成大纲"):
                with st.spinner("生成大纲..."):
                    agent = PlotAgent()
                    outline = agent.generate_outline(
                        user_request or "请生成完整的小说大纲",
                        project.get("worldview", {}),
                        project.get("characters", {})
                    )
                    st.session_state.project_manager.update_project(
                        project_id, {"plot_outline": outline}
                    )
                    st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                    st.success("大纲生成完成！")
        
        with quick_col4:
            if st.button("✍️ 写新章节"):
                with st.spinner("写作中..."):
                    agent = WritingAgent()
                    chapters = project.get("chapters", [])
                    chapter_num = len(chapters) + 1
                    
                    chapter = agent.write_chapter(
                        f"第{chapter_num}章",
                        {},
                        project.get("worldview", {}),
                        project.get("characters", {}),
                        chapters[-3:] if chapters else None
                    )
                    
                    chapter_data = {
                        "number": chapter_num,
                        "title": f"第{chapter_num}章",
                        "content": chapter["content"],
                        "status": "draft"
                    }
                    chapters.append(chapter_data)
                    st.session_state.project_manager.update_project(
                        project_id, {"chapters": chapters}
                    )
                    st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                    st.success("章节写作完成！")
    
    with tab2:
        st.subheader("世界观设定")
        
        worldview = project.get("worldview", {})
        if worldview:
            if isinstance(worldview, dict):
                for key, value in worldview.items():
                    with st.expander(f"📌 {key}", expanded=True):
                        st.write(value)
            else:
                st.write(worldview)
        else:
            st.info("还没有世界观设定，去创作页生成吧！")
        
        st.divider()
        edit_worldview = st.text_area(
            "编辑世界观",
            value=json.dumps(worldview, ensure_ascii=False, indent=2) if isinstance(worldview, dict) else str(worldview),
            height=300
        )
        if st.button("更新世界观"):
            try:
                new_worldview = json.loads(edit_worldview)
                st.session_state.project_manager.update_project(
                    project_id, {"worldview": new_worldview}
                )
                st.success("世界观已更新！")
                st.rerun()
            except:
                st.session_state.project_manager.update_project(
                    project_id, {"worldview": edit_worldview}
                )
                st.success("世界观已更新！")
                st.rerun()
    
    with tab3:
        st.subheader("人物设定")
        
        characters = project.get("characters", {})
        if characters:
            for char_id, char in characters.items():
                with st.expander(f"👤 {char.get('name', '未命名')}", expanded=False):
                    if isinstance(char, dict):
                        for key, value in char.items():
                            if key != "id":
                                st.markdown(f"**{key}**: {value}")
                    else:
                        st.write(char)
        else:
            st.info("还没有人物设定，去创作页生成吧！")
    
    with tab4:
        st.subheader("情节大纲")
        
        outline = project.get("plot_outline", {})
        if outline:
            if isinstance(outline, dict):
                for key, value in outline.items():
                    with st.expander(f"📋 {key}", expanded=True):
                        st.write(value)
            else:
                st.write(outline)
        else:
            st.info("还没有情节大纲，去创作页生成吧！")
    
    with tab5:
        st.subheader("章节列表")
        
        chapters = project.get("chapters", [])
        if chapters:
            for chapter in chapters:
                with st.expander(f"第{chapter.get('number', '?')}章: {chapter.get('title', '')}"):
                    content = chapter.get("content", "")
                    st.markdown(content)
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.subheader("质量检查")
                        if st.button(f"🔍 检查此章节", key=f"check_{chapter['number']}"):
                            with st.spinner("检查中..."):
                                agent = QualityCheckAgent()
                                report = agent.check_quality(
                                    content,
                                    project.get("worldview", {}),
                                    project.get("characters", {}),
                                    [c for c in chapters if c["number"] < chapter["number"]]
                                )
                                st.json(report)
                    
                    with col2:
                        st.subheader("人类反馈")
                        feedback = st.text_area(
                            "反馈意见",
                            key=f"feedback_{chapter['number']}"
                        )
                        suggestions = st.text_input(
                            "修改建议（用逗号分隔）",
                            key=f"suggest_{chapter['number']}"
                        )
                        if st.button(f"💬 提交反馈", key=f"submit_feedback_{chapter['number']}"):
                            st.session_state.project_manager.add_human_review(
                                project_id,
                                chapter["number"],
                                feedback,
                                [s.strip() for s in suggestions.split(",")]
                            )
                            st.success("反馈已提交！")
        
        else:
            st.info("还没有章节，去创作页写作吧！")
    
    with tab6:
        st.subheader("项目管理")
        
        st.write(f"**创建时间**: {project.get('created_at', 'N/A')}")
        st.write(f"**更新时间**: {project.get('updated_at', 'N/A')}")
        st.write(f"**当前版本**: {project.get('current_version', 1)}")
        st.write(f"**章节数**: {len(project.get('chapters', []))}")
        st.write(f"**人物数**: {len(project.get('characters', {}))}")
        
        st.divider()
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("人类反馈记录")
            reviews = st.session_state.project_manager.get_human_reviews(project_id)
            if reviews:
                for review in reviews:
                    with st.expander(f"第{review['chapter_number']}章 - {review['created_at'][:10]}"):
                        st.write(f"反馈: {review['feedback']}")
                        st.write(f"建议: {', '.join(review['suggestions'])}")
            else:
                st.info("暂无反馈记录")
        
        with col2:
            st.subheader("导出项目")
            if st.button("导出JSON"):
                export_data = json.dumps(project, ensure_ascii=False, indent=2)
                st.download_button(
                    "下载JSON文件",
                    export_data,
                    file_name=f"{project['name']}.json",
                    mime="application/json"
                )


else:
    st.info("👈 请从侧边栏选择或创建一个项目开始创作！")
    
    st.divider()
    
    st.subheader("系统特点")
    feat_col1, feat_col2, feat_col3 = st.columns(3)
    
    with feat_col1:
        st.markdown("""
        🤖 **多Agent协作**
        - 世界观Agent
        - 人物Agent
        - 情节Agent
        - 写作Agent
        - 质检Agent
        """)
    
    with feat_col2:
        st.markdown("""
        🧠 **防止灾难性遗忘**
        - 向量知识库
        - 一致性检查
        - 版本管理
        """)
    
    with feat_col3:
        st.markdown("""
        👤 **人类-in-the-loop**
        - 人工审核
        - 反馈迭代
        - 分支管理
        """)
    
    st.divider()
    
    st.subheader("快速开始")
    st.markdown("""
    1. 在侧边栏点击「新建项目」
    2. 填写项目信息并创建
    3. 选择项目开始创作！
    """)


st.markdown("---")
st.caption("Powered by 阿里云DashScope & LangGraph")
