import streamlit as st
import json
import time
from datetime import datetime
from dotenv import load_dotenv

from config import settings
from knowledge_base import ProjectManager, MemoryManager
from agents import OrchestratorAgent
import streamlit.components.v1 as components

load_dotenv()

st.set_page_config(
    page_title="小说创作工作台 v2.0",
    page_icon="✍️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 注入美化的CSS
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Noto+Sans+SC:wght@300;400;500;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', 'Noto Sans SC', sans-serif !important;
    }
    
    /* 玻璃拟物卡片 & 深色主题 */
    .stApp { background-color: #121212; color: #e0e0e0; }
    .css-1d391kg { background-color: #1E1E1E; }
    
    /* 自定义滚动条 */
    ::-webkit-scrollbar { width: 8px; height: 8px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: #444; border-radius: 4px; }
    ::-webkit-scrollbar-thumb:hover { background: #666; }
    
    /* Tab导航美化 */
    .stTabs [data-baseweb="tab-list"] {
        gap: 16px;
        border-bottom: 1px solid #333;
        padding-bottom: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        background: transparent !important;
        border: none !important;
        color: #9e9e9e;
        font-weight: 500;
        font-size: 15px;
        transition: all 0.3s;
    }
    .stTabs [aria-selected="true"] {
        color: #FF6B35 !important;
        border-bottom: 2px solid #FF6B35 !important;
    }
    
    /* 按钮互动体验 */
    .stButton>button {
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
        border: 1px solid #333;
        background-color: #1E1E1E;
        color: #E0E0E0;
    }
    .stButton>button:hover {
        transform: translateY(-2px) scale(1.02);
        border-color: #FF6B35;
        color: #FF6B35;
        box-shadow: 0 4px 12px rgba(255, 107, 53, 0.15);
    }
    .stButton>button[data-testid="baseButton-primary"] {
        background: linear-gradient(135deg, #FF6B35 0%, #ff8555 100%);
        border: none;
        color: white;
    }
    .stButton>button[data-testid="baseButton-primary"]:hover {
        box-shadow: 0 6px 15px rgba(255, 107, 53, 0.4);
        color: white;
    }
    
    /* 输入框 */
    .stTextInput>div>div>input, .stTextArea>div>div>textarea {
        border-radius: 8px;
        background-color: #1a1a1a;
        border: 1px solid #333;
        padding: 12px;
        color: #fff;
        transition: all 0.3s ease;
    }
    .stTextInput>div>div>input:focus, .stTextArea>div>div>textarea:focus {
        border-color: #FF6B35;
        box-shadow: 0 0 0 1px #FF6B35;
    }
    
    /* 卡片区域 */
    .stExpander {
        background: #1E1E1E !important;
        border: 1px solid #333 !important;
        border-radius: 8px !important;
    }
    
    .stProgress .st-bo {
        background-color: #333;
    }
    .stProgress .st-bp {
        background: linear-gradient(90deg, #FF6B35 0%, #ff8555 100%);
    }
    
    /* Markdown Text */
    .chapter-content {
        background: #1E1E1E;
        padding: 24px;
        border-radius: 8px;
        border: 1px solid #333;
        line-height: 2;
        font-size: 16px;
    }
    
    /* 隐藏 Streamlit 默认顶部 padding */
    .css-18e3th9 { padding-top: 2rem; }
</style>
""", unsafe_allow_html=True)

# JS Keyboard shortcuts disabled to avoid components.html deprecation warnings

def init_session_state():
    if "current_project" not in st.session_state:
        st.session_state.current_project = None
    if "project_manager" not in st.session_state:
        st.session_state.project_manager = ProjectManager()
    if "orchestrator" not in st.session_state:
        st.session_state.orchestrator = OrchestratorAgent()

init_session_state()

with st.sidebar:
    st.header("创作工作台")
    if st.button("➕ 新建项目", use_container_width=True, type="primary"):
        st.session_state.show_new_project = True
        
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
                st.toast(f"项目 {project_name} 创建成功！", icon="✅")
                st.rerun()
    
    st.markdown("---")
    st.subheader("项目列表")
    projects = st.session_state.project_manager.list_projects()
    for project in projects:
        project_id = project["id"]
        project_name = project["name"]
        
        # Calculate stats
        full_proj = st.session_state.project_manager.get_project(project_id) or {}
        chaps = full_proj.get("chapters") or []
        total_words = sum((c or {}).get("word_count", 0) or 0 for c in chaps)
        last_updated = (full_proj.get("updated_at") or "")[:10]
        
        # Display as card button
        btn_label = f"📖 {project_name}\n\n字数: {total_words} | 更新: {last_updated}"
        if st.button(
            btn_label,
            key=f"proj_{project_id}",
            use_container_width=True,
            help="点击进入项目"
        ):
            st.session_state.current_project = full_proj
            st.rerun()

if st.session_state.current_project:
    project = st.session_state.current_project
    project_id = project["id"]
    
    chapters = sorted(project.get("chapters") or [], key=lambda c: (c or {}).get("number", 0))
    review_batches = project.get("review_batches") or []
    pending_batches = [
        b for b in review_batches
        if (b or {}).get("status") not in {"approved", "force_approved"}
    ]
    total_words = sum((c or {}).get("word_count", 0) or 0 for c in chapters)
    
    # Top fixed bar
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        st.header(f"📖 {project['name']}")
        st.caption(project.get("description", "无描述"))
    with col2:
        st.metric("总字数", f"{total_words:,}")
    with col3:
        status_text = f"📝 待审 {len(pending_batches)} 批" if pending_batches else "✅ 已保存"
        st.metric("状态", status_text)
        
    st.markdown("---")
    
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "🎯 创作流程", "🌍 知识库设定", "📋 大纲视图", "📖 章节检阅", "🧠 记忆引擎", "⚙️ 项目管理"
    ])
    
    with tab1:
        st.subheader("AI创作流程")
        
        outlines = project.get("volume_outlines") or []
        if not outlines and project.get("volume_outline"):
            outlines = [project.get("volume_outline")]
            
        if not outlines:
            st.info("💡 尚未生成大纲。请先生成第一卷大纲以开始创作。")
            
            theme = st.text_area("输入小说主题/分卷要求", height=100, placeholder="描述这卷/这个阶段的主线、风格，例如：'这是全书的第一卷，主要讲主角进入新手村...'")
            
            if st.button("📋 生成第一卷大纲", type="primary"):
                if theme:
                    with st.spinner("⏳ 正在根据您的创意生成大纲，请稍候..."):
                        outline = st.session_state.orchestrator.generate_volume_outline(project_id, theme)
                        st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                        st.toast("大纲生成成功！", icon="🎉")
                        st.rerun()
        else:
            outline = outlines[-1] or {} if outlines else {}
            st.success(f"✅ 当前正在创作：第 {len(outlines)} 卷《{(outline or {}).get('volume_name') or '未命名卷'}》 | 状态：🔄 连载中")
            
            chapter_summaries = (outline or {}).get("chapter_summaries") or []
            target_chapters = (outline or {}).get("chapter_count") or len(chapter_summaries)
            
            if chapter_summaries:
                start_chap = (chapter_summaries[0] or {}).get("chapter_number", 1) if chapter_summaries else 1
                vol_chapters_written = len([c for c in chapters if (c or {}).get("number", 0) >= start_chap])
            else:
                vol_chapters_written = len(chapters)
            
            progress = min(vol_chapters_written / target_chapters, 1.0) if target_chapters else 0.0
            
            st.markdown(f"**本卷进度**：已写 {vol_chapters_written} / {target_chapters} 章 （全书总计已写 {len(chapters)} 章）")
            st.progress(progress)
            
            st.markdown("<br>", unsafe_allow_html=True)
            col1, col2 = st.columns(2)
            
            with col1:
                if st.button("✨ 写新章节", type="primary", use_container_width=True, help="生成下一章节的内容"):
                    with st.spinner("⏳ 正在创作单章中，请耐心等待..."):
                        result = st.session_state.orchestrator.write_chapter(project_id)
                        st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                        st.toast("单章草稿已进入待审区！", icon="✅")
                        
                        check_res = result.get("consistency_check") or {}
                        if any((i or {}).get("severity") == "critical" for i in (check_res.get("issues") or [])):
                            st.warning("检测到严重一致性问题，批次已进入待修订状态。")
                         
                        st.session_state.last_generated = [result["chapter"]]
                        st.rerun()
            
            with col2:
                if st.button("📚 批量创作三章 (推荐)", type="primary", use_container_width=True, help="连续生成三章，保持剧情连贯性"):
                    with st.spinner("⏳ 正在全力创作三章中，这可能需要几分钟的时间..."):
                        payload = st.session_state.orchestrator.write_three_chapters(project_id)
                        st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                        st.toast("三章草稿已进入待审区！", icon="🎉")
                         
                        st.session_state.last_generated = [r["chapter"] for r in payload.get("results", [])]
                        st.rerun()

            pending_batches = [
                b for b in (st.session_state.current_project or project).get("review_batches", [])
                if (b or {}).get("status") not in {"approved", "force_approved"}
            ]
            if pending_batches:
                st.markdown("---")
                st.markdown("### 💬 待审批次")

                for batch in pending_batches:
                    batch_id = batch.get("id")
                    batch_status = batch.get("status", "draft")
                    chapters_in_batch = sorted(batch.get("chapters") or [], key=lambda c: (c or {}).get("number", 0))
                    status_label = "待修订" if batch_status == "needs_revision" else "草稿待审"
                    title = f"{status_label}｜第{batch.get('chapter_start')}-{batch.get('chapter_end')}章｜{batch_id}"

                    with st.expander(title, expanded=True):
                        if batch_status == "needs_revision":
                            st.warning("软门禁发现严重问题：建议先重写相关单章，也可以强制通过。")
                        else:
                            st.info("草稿尚未写入正式章节；审核通过后会晋升章节和正式记忆。")

                        consistency_checks = batch.get("consistency_checks") or {}
                        for chap in chapters_in_batch:
                            chapter_num = chap.get("number")
                            check_res = consistency_checks.get(str(chapter_num), {}) or {}

                            st.markdown(f"#### 第{chapter_num}章：{chap.get('title') or '未命名'}")
                            st.caption(f"字数：{chap.get('word_count', 0)}｜摘要：{chap.get('summary') or '暂无摘要'}")

                            issues = check_res.get("issues") or []
                            suggestions_for_chapter = check_res.get("suggestions") or []
                            if issues:
                                st.markdown("**一致性问题**")
                                for issue in issues:
                                    if isinstance(issue, dict):
                                        severity = issue.get("severity", "warning")
                                        desc = issue.get("description", "")
                                        location = issue.get("location", "")
                                        st.write(f"- [{severity}] {desc} {location}")
                                    else:
                                        st.write(f"- {issue}")
                            else:
                                st.success("一致性检查未发现明显问题。")

                            if suggestions_for_chapter:
                                st.markdown("**修改建议**")
                                for suggestion in suggestions_for_chapter:
                                    st.write(f"- {suggestion}")

                            show_draft_content = st.checkbox(
                                f"显示第{chapter_num}章草稿正文",
                                key=f"show_draft_content_{batch_id}_{chapter_num}"
                            )
                            if show_draft_content:
                                st.markdown(f"<div class='chapter-content'>{chap.get('content') or ''}</div>", unsafe_allow_html=True)

                            with st.form(f"rewrite_batch_{batch_id}_{chapter_num}"):
                                chapter_feedback = st.text_area(
                                    "本章重写意见",
                                    placeholder="例如：承接上一章结尾，强化主角反应，修复某个设定矛盾...",
                                    key=f"rewrite_feedback_{batch_id}_{chapter_num}"
                                )
                                rewrite_submitted = st.form_submit_button(f"🔄 重写第{chapter_num}章")
                                if rewrite_submitted:
                                    with st.spinner(f"⏳ 正在重写第{chapter_num}章草稿..."):
                                        result = st.session_state.orchestrator.rewrite_batch_chapter(
                                            project_id,
                                            batch_id,
                                            chapter_num,
                                            chapter_feedback
                                        )
                                        st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                                        st.session_state.last_generated = [result["chapter"]]
                                        st.toast(f"第{chapter_num}章草稿已重写。", icon="✅")
                                        st.rerun()

                            st.divider()

                        draft_mem_count = len(batch.get("draft_memories") or [])
                        history_count = len(batch.get("draft_history") or [])
                        st.caption(f"草稿记忆：{draft_mem_count} 条｜历史草稿备份：{history_count} 条")

                        review_feedback = st.text_area(
                            "整组审核意见",
                            placeholder="通过、整体问题、下一轮创作注意事项...",
                            key=f"batch_review_feedback_{batch_id}"
                        )
                        suggestions = st.text_input(
                            "具体建议（用逗号分隔）",
                            key=f"batch_review_suggestions_{batch_id}"
                        )
                        parsed_suggestions = [s.strip() for s in suggestions.split(",") if s.strip()] if suggestions else []

                        approve_col, force_col = st.columns(2)
                        with approve_col:
                            if st.button("✅ 审核通过并晋升正式章节", key=f"approve_{batch_id}", use_container_width=True):
                                try:
                                    st.session_state.orchestrator.approve_review_batch(
                                        project_id,
                                        batch_id,
                                        review_feedback,
                                        parsed_suggestions,
                                        force=False
                                    )
                                    st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                                    st.session_state.last_generated = []
                                    st.toast("批次已审核通过并晋升正式章节。", icon="✅")
                                    st.rerun()
                                except ValueError as exc:
                                    st.error(str(exc))

                        with force_col:
                            if st.button("⚠️ 强制通过", key=f"force_approve_{batch_id}", use_container_width=True):
                                st.session_state.orchestrator.approve_review_batch(
                                    project_id,
                                    batch_id,
                                    review_feedback,
                                    parsed_suggestions,
                                    force=True
                                )
                                st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                                st.session_state.last_generated = []
                                st.toast("批次已强制通过。", icon="⚠️")
                                st.rerun()
            
            if "last_generated" in st.session_state and st.session_state.last_generated:
                st.markdown("---")
                st.markdown("### ✨ 最新生成的内容")
                for chap in st.session_state.last_generated:
                    with st.expander(f"第{chap.get('number')}章：{chap.get('title', '未命名')} ({chap.get('word_count', 0)}字) - 默认展开", expanded=True):
                        st.markdown(f"<div class='chapter-content'>{chap.get('content', '')}</div>", unsafe_allow_html=True)
    
    with tab2:
        st.subheader("🌍 知识库设定 (RAG)")
        st.markdown("完善小说的世界观、大纲、人物设定。系统在生成剧情和正文时将以此为准。")
        
        with st.form("knowledge_base_form"):
            world_view = st.text_area("🌍 世界观设定", value=project.get("world_view", ""), height=150, placeholder="魔法体系、修仙境界、社会结构等...")
            synopsis = st.text_area("📖 整体大纲", value=project.get("synopsis", ""), height=150, placeholder="核心矛盾、主线剧情走向...")
            characters = st.text_area("👥 主要人物", value=project.get("characters", ""), height=150, placeholder="主角性格、配角动机、势力范围...")
            
            kb_submitted = st.form_submit_button("保存知识库设定")
            if kb_submitted:
                st.session_state.project_manager.update_project(project_id, {
                    "world_view": world_view,
                    "synopsis": synopsis,
                    "characters": characters
                })
                st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                st.toast("知识库设定已保存！", icon="✅")
                st.rerun()

    with tab3:
        st.subheader("📋 大纲视图")
        
        outlines = project.get("volume_outlines") or []
        if not outlines and project.get("volume_outline"):
            outlines = [project.get("volume_outline")]
            
        if outlines:
            for idx, outline in enumerate(outlines):
                outline = outline or {}
                with st.expander(f"📚 {outline.get('volume_name') or f'第{idx+1}卷'}", expanded=(idx == len(outlines)-1)):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.write(f"**建议章节数**：{outline.get('chapter_count') or 0}")
                    with col2:
                        st.write(f"**核心冲突**：{outline.get('core_conflict') or ''}")
                    
                    st.markdown("**结构**")
                    structure = outline.get("structure") or {}
                    st.info(f"开端：{structure.get('beginning') or ''}\n\n发展：{structure.get('development') or ''}\n\n高潮：{structure.get('climax') or ''}\n\n结尾：{structure.get('ending_suspense') or ''}")
                    
                    st.markdown("**章节梗概**")
                    for summary in (outline.get("chapter_summaries") or []):
                        summary = summary or {}
                        st.markdown(f"**第{summary.get('chapter_number', 0)}章：{summary.get('title') or ''}**")
                        st.caption(summary.get('summary') or '')
                        
                    st.markdown("<br>", unsafe_allow_html=True)
                    if st.button(f"🗑️ 删除此卷大纲", key=f"del_outline_{idx}"):
                        st.session_state.project_manager.delete_volume_outline(project_id, idx)
                        st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                        st.toast("大纲已删除！", icon="✅")
                        st.rerun()

            st.divider()
            st.markdown("### ➕ 添加后续分卷大纲")
            st.info("您可以在此基础上继续生成下一卷的大纲。AI会自动参考前文和记忆。")
            with st.form("add_next_volume_form"):
                theme_feedback = st.text_area("下一卷大纲要求", placeholder="例如：第二卷开始，主角进入宗门大比，请写20章...")
                submitted = st.form_submit_button("💡 生成下一卷大纲")
                
                if submitted:
                    if theme_feedback:
                        with st.spinner("⏳ 正在结合前文生成下一卷大纲..."):
                            st.session_state.orchestrator.generate_volume_outline(project_id, theme_feedback)
                            st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                            st.toast("下一卷大纲已生成！", icon="✅")
                            st.rerun()
                    else:
                        st.error("请先输入要求。")
        else:
            st.info("还没有大纲，请先在创作流程中生成。")
    
    with tab4:
        st.subheader("📖 章节检阅")
        
        if chapters:
            for chapter in chapters:
                chapter = chapter or {}
                chapter_num = chapter.get('number', 0)
                with st.expander(f"第{chapter_num}章：{chapter.get('title') or ''} ({chapter.get('word_count') or 0}字)"):
                    st.markdown(f"<div class='chapter-content'>{chapter.get('content') or ''}</div>", unsafe_allow_html=True)
                    
                    st.markdown("<br>", unsafe_allow_html=True)
                    with st.form(f"regen_form_{chapter_num}"):
                        chapter_feedback = st.text_area("重写意见 (可选)", placeholder="例如：加入一段主角的内心独白，或者让这一段的打斗再激烈一些...")
                        if st.form_submit_button(f"🔄 生成本章待审重写草稿"):
                            with st.spinner(f"⏳ 正在根据您的意见生成第{chapter_num}章待审草稿，请耐心等待..."):
                                result = st.session_state.orchestrator.write_chapter(project_id, target_chapter_num=chapter_num, feedback=chapter_feedback)
                                st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                                st.session_state.last_generated = [result["chapter"]]
                                st.toast(f"第{chapter_num}章重写草稿已进入待审区。", icon="✅")
                                st.rerun()
                    
                    if st.button(f"🗑️ 删除第{chapter_num}章", key=f"del_chap_{chapter_num}"):
                        st.session_state.project_manager.delete_chapter(project_id, chapter_num)
                        st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                        st.toast(f"第{chapter_num}章已彻底删除！", icon="✅")
                        st.rerun()
        else:
            st.info("还没有章节，请先创作。")
    
    with tab5:
        st.subheader("🧠 记忆引擎")
        
        memory_manager = MemoryManager(project_id)
        memories = memory_manager.get_all_memories()
        
        if memories:
            for mem in memories:
                st.markdown(f"**{mem.get('type', 'general').upper()}** - *{mem.get('created_at', '')}*")
                st.info(mem.get('content', ''))
        else:
            st.info("系统暂未提取到有效记忆。")

        draft_memories = []
        for batch in project.get("review_batches") or []:
            if (batch or {}).get("status") not in {"approved", "force_approved"}:
                for mem in batch.get("draft_memories") or []:
                    draft_memories.append((batch.get("id"), mem))

        if draft_memories:
            st.divider()
            st.subheader("待审草稿记忆")
            for batch_id, mem in draft_memories:
                metadata = mem.get("metadata") or {}
                st.markdown(
                    f"**{mem.get('type', 'general').upper()}**｜批次 {batch_id}｜第{metadata.get('chapter', '?')}章｜{mem.get('importance', 'medium')}"
                )
                st.info(mem.get("content", ""))
        
        st.divider()
        
        with st.form("add_memory_form"):
            manual_memory = st.text_area("手动注入记忆", placeholder="记录关键伏笔、人物关系变化...")
            memory_type = st.selectbox("记忆类型", ["character", "setting", "plot", "relationship", "item", "general"])
            if st.form_submit_button("💾 添加记忆"):
                if manual_memory:
                    memory_manager.add_memory(memory_type, manual_memory)
                    st.toast("记忆已注入！", icon="✅")
                    st.rerun()
    
    with tab6:
        st.subheader("⚙️ 项目管理")
        
        col1, col2 = st.columns(2)
        with col1:
            st.write(f"**创建时间**：{project.get('created_at', 'N/A')}")
            st.write(f"**章节数量**：{len(project.get('chapters', []))}")
            st.write(f"**待审批次**：{len(pending_batches)}")
        with col2:
            st.write(f"**最后更新**：{project.get('updated_at', 'N/A')}")
            st.write(f"**审核记录**：{len(project.get('reviews', []))}")
            st.write(f"**全部批次**：{len(project.get('review_batches', []))}")
        
        st.divider()
        
        st.subheader("历史审核")
        reviews = project.get('reviews', [])
        if reviews:
            for review in reviews:
                with st.expander(f"第{review.get('chapter_start')}-{review.get('chapter_end')}章节点审核"):
                    if review.get("batch_id"):
                        st.write(f"**批次**：{review.get('batch_id')}")
                    if review.get("forced_approval"):
                        st.warning("本批次为强制通过。")
                    st.write(f"**反馈**：{review.get('feedback', '')}")
                    if review.get('suggestions'):
                        st.write("**具体建议**：")
                        for sug in review.get('suggestions'):
                            st.write(f"- {sug}")
        else:
            st.info("暂无历史审核记录。")
        
        st.divider()
        
        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            export_data = json.dumps(project, ensure_ascii=False, indent=2)
            st.download_button(
                "📥 导出JSON数据备份",
                export_data,
                file_name=f"{project['name']}.json",
                mime="application/json",
                use_container_width=True
            )
        
        with col_btn2:
            if st.button("🔄 重新加载项目", use_container_width=True):
                st.session_state.current_project = st.session_state.project_manager.get_project(project_id)
                st.rerun()

else:
    st.info("👈 请从左侧边栏选择或新建一个长篇小说项目，开始创作旅程。")
    
    st.divider()
    
    st.subheader("💡 核心优势")
    feat_col1, feat_col2, feat_col3 = st.columns(3)
    
    with feat_col1:
        st.markdown("""
        **🎯 模块化创作引擎**
        - 全局大纲精准导向
        - RAG 知识库强力介入
        - 三章一组批量高效生成
        """)
    
    with feat_col2:
        st.markdown("""
        **🧠 动态记忆护航**
        - 防止长篇灾难性遗忘
        - 自动提取伏笔与人设
        - 逻辑一致性严密校验
        """)
    
    with feat_col3:
        st.markdown("""
        **💬 人机共创回路**
        - 里程碑式审核打断
        - 单章反馈重写机制
        - 沉浸式工作台体验
        """)

st.markdown("---")
st.caption("Novel Writing Agent System v2.0 - Immersive Workbench")
