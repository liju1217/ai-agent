import json
from html import escape
from typing import Any, Dict, List

import streamlit as st
from dotenv import load_dotenv

from agents import OrchestratorAgent
from knowledge_base import MemoryManager, ProjectManager, RuleEngine
from utils import LLMFactory


load_dotenv()

st.set_page_config(
    page_title="长篇小说创作台 v3",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
    :root { --accent:#ff7a45; --panel:#17191f; --line:#2a2d36; --muted:#9298a5; }
    .stApp { background:#0f1116; color:#f2f3f5; }
    [data-testid="stSidebar"] { background:#14161c; border-right:1px solid var(--line); }
    .block-container { max-width:1500px; padding-top:1.4rem; }
    .hero { padding:1.2rem 1.35rem; border:1px solid var(--line); border-radius:16px;
            background:linear-gradient(120deg,#1d2028 0%,#15171d 72%); margin-bottom:1rem; }
    .hero h1 { margin:0; font-size:1.8rem; }
    .hero p { color:var(--muted); margin:.35rem 0 0; }
    .stage { border:1px solid var(--line); border-radius:12px; padding:.8rem; text-align:center; color:var(--muted); }
    .stage.active { border-color:var(--accent); color:white; background:rgba(255,122,69,.10); }
    .story-card { min-height:250px; border:1px solid var(--line); border-radius:14px; padding:1rem;
                  background:var(--panel); }
    .story-card h4 { margin:.1rem 0 .7rem; color:#fff; }
    .eyebrow { color:var(--accent); font-size:.78rem; letter-spacing:.08em; text-transform:uppercase; }
    .muted { color:var(--muted); }
    .ledger { border-left:3px solid #596275; padding:.4rem .8rem; margin:.45rem 0; }
    .stButton>button { border-radius:9px; border:1px solid #343844; font-weight:600; }
    .stButton>button[data-testid="baseButton-primary"] { background:var(--accent); border-color:var(--accent); }
    .stTextArea textarea, .stTextInput input { background:#15171d; }
    [data-testid="stMetric"] { background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:.7rem 1rem; }
    .stTabs [data-baseweb="tab-list"] { gap:.7rem; border-bottom:1px solid var(--line); }
    .stTabs [aria-selected="true"] { color:var(--accent); }
</style>
""",
    unsafe_allow_html=True,
)


STAGE_LABELS = {
    "foundation": "设定",
    "outline": "大纲",
    "planning": "规划",
    "drafting": "写作",
    "review": "审校",
}
SCOPE_LABELS = {
    "全流程": "all",
    "大纲": "outline",
    "章节规划": "planning",
    "正文写作": "writing",
    "审校": "review",
}
SCORE_LABELS = {
    "continuity": "连续性",
    "character": "人物",
    "pacing": "节奏",
    "payoff": "兑现",
    "style": "文风",
}


def init_session_state() -> None:
    if "project_manager" not in st.session_state:
        st.session_state.project_manager = ProjectManager()
    if "orchestrator" not in st.session_state:
        st.session_state.orchestrator = OrchestratorAgent()
    if "current_project" not in st.session_state:
        st.session_state.current_project = None
    if "last_generated" not in st.session_state:
        st.session_state.last_generated = []


def safe_text(value: Any) -> str:
    return escape(str(value or ""))


def refresh_project(project_id: str, rerun: bool = True) -> Dict[str, Any]:
    project = st.session_state.project_manager.get_project(project_id)
    st.session_state.current_project = project
    if rerun:
        st.rerun()
    return project


def latest_outline(project: Dict[str, Any]) -> Dict[str, Any]:
    outlines = project.get("volume_outlines") or []
    if not outlines and project.get("volume_outline"):
        outlines = [project["volume_outline"]]
    return (outlines[-1] or {}) if outlines else {}


def next_chapter_number(project: Dict[str, Any]) -> int:
    numbers = [(chapter or {}).get("number", 0) for chapter in (project.get("chapters") or [])]
    for batch in project.get("review_batches") or []:
        if (batch or {}).get("status") not in {"approved", "force_approved"}:
            numbers.extend(batch.get("chapter_numbers") or [])
    return max(numbers or [0]) + 1


def chapter_outline_summary(project: Dict[str, Any], chapter_num: int) -> str:
    for item in latest_outline(project).get("chapter_summaries") or []:
        if (item or {}).get("chapter_number") == chapter_num:
            return item.get("summary") or ""
    return ""


def pending_batches(project: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [
        batch for batch in (project.get("review_batches") or [])
        if (batch or {}).get("status") not in {"approved", "force_approved"}
    ]


def render_scores(scores: Dict[str, Any], prefix: str) -> None:
    if not scores:
        st.caption("暂无质量评分")
        return
    cols = st.columns(5)
    for index, key in enumerate(("continuity", "character", "pacing", "payoff", "style")):
        value = scores.get(key, 0)
        try:
            numeric = max(0, min(100, int(value)))
        except (TypeError, ValueError):
            numeric = 0
        with cols[index]:
            st.caption(SCORE_LABELS[key])
            st.progress(numeric / 100, text=str(numeric))


def render_review_center(project_id: str, project: Dict[str, Any]) -> None:
    batches = pending_batches(project)
    if not batches:
        st.success("当前没有待审草稿。")
        return

    for batch in batches:
        batch_id = batch.get("id")
        status = batch.get("status", "draft")
        title = f"第{batch.get('chapter_start')}-{batch.get('chapter_end')}章 · {batch_id}"
        with st.expander(title, expanded=True):
            if status == "needs_revision":
                st.error("发现阻断级连续性问题；建议先重写，或在明确风险后强制通过。")
            else:
                st.info("草稿、状态变更和新记忆会在审核通过后一起写入正式账本。")

            checks = batch.get("consistency_checks") or {}
            state_updates = batch.get("state_updates") or {}
            for chapter in sorted(batch.get("chapters") or [], key=lambda item: (item or {}).get("number", 0)):
                chapter_num = chapter.get("number")
                check = checks.get(str(chapter_num), {}) or {}
                state_update = state_updates.get(str(chapter_num), {}) or {}
                st.markdown(f"#### 第{chapter_num}章 · {chapter.get('title') or '未命名'}")
                st.caption(f"{chapter.get('word_count', 0)} 字｜{chapter.get('summary') or '暂无摘要'}")
                render_scores(state_update.get("quality_scores") or check.get("quality_scores") or {}, f"score-{batch_id}-{chapter_num}")

                issues = check.get("issues") or []
                if issues:
                    for issue in issues:
                        if isinstance(issue, dict):
                            severity = issue.get("severity", "warning")
                            st.write(f"- **{severity}** · {issue.get('description', '')} {issue.get('location', '')}")
                        else:
                            st.write(f"- {issue}")
                else:
                    st.success("一致性检查未发现明显问题。")

                state_col, body_col = st.columns([1, 2])
                with state_col:
                    st.caption(
                        f"拟写入：实体 {len(state_update.get('entities') or [])}｜"
                        f"关系 {len(state_update.get('relationship_changes') or [])}｜"
                        f"时间事件 {len(state_update.get('timeline_events') or [])}"
                    )
                    if state_update.get("quality_summary"):
                        st.warning(state_update["quality_summary"])
                with body_col:
                    if st.checkbox("查看正文", key=f"show-{batch_id}-{chapter_num}"):
                        st.markdown(chapter.get("content") or "")

                with st.form(f"rewrite-{batch_id}-{chapter_num}"):
                    feedback = st.text_area(
                        "单章重写意见",
                        placeholder="指出要修复的因果、状态、节奏或文风问题。",
                        key=f"rewrite-feedback-{batch_id}-{chapter_num}",
                    )
                    if st.form_submit_button("重写本章草稿"):
                        with st.spinner("正在重写并重新计算状态账本..."):
                            result = st.session_state.orchestrator.rewrite_batch_chapter(
                                project_id, batch_id, chapter_num, feedback
                            )
                        st.session_state.last_generated = [result["chapter"]]
                        refresh_project(project_id)
                st.divider()

            review_feedback = st.text_area("整批审核意见", key=f"review-feedback-{batch_id}")
            suggestions_text = st.text_input("下一轮注意事项（逗号分隔）", key=f"review-suggestions-{batch_id}")
            suggestions = [value.strip() for value in suggestions_text.split(",") if value.strip()]
            approve_col, force_col, discard_col = st.columns(3)
            with approve_col:
                if st.button("审核通过并回写账本", key=f"approve-{batch_id}", type="primary", use_container_width=True):
                    try:
                        st.session_state.orchestrator.approve_review_batch(
                            project_id, batch_id, review_feedback, suggestions
                        )
                        st.session_state.last_generated = []
                        refresh_project(project_id)
                    except ValueError as exc:
                        st.error(str(exc))
            with force_col:
                if st.button("带风险强制通过", key=f"force-{batch_id}", use_container_width=True):
                    st.session_state.orchestrator.approve_review_batch(
                        project_id, batch_id, review_feedback, suggestions, force=True
                    )
                    st.session_state.last_generated = []
                    refresh_project(project_id)
            with discard_col:
                if st.button("废弃整批草稿", key=f"discard-{batch_id}", use_container_width=True):
                    st.session_state.orchestrator.delete_review_batch(project_id, batch_id)
                    st.session_state.last_generated = []
                    refresh_project(project_id)


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("## ✦ Story Studio")
        st.caption("结构化长篇共创系统 · v3")

        with st.expander("模型连接"):
            provider_status = LLMFactory().get_status()
            if provider_status["available"]:
                st.success(provider_status["label"])
                st.caption(provider_status["message"])
            else:
                st.warning(provider_status["message"])

            if provider_status["provider"] == "antigravity_cli":
                st.caption("账号授权由 agy 安全存储在本机，本项目不会保存 Google 密码或 API Key。")
                if not provider_status["available"]:
                    st.code(
                        "irm https://antigravity.google/cli/install.ps1 | iex\nagy",
                        language="powershell",
                    )
            else:
                st.caption("当前使用 DashScope API；可在 .env 中改回 LLM_PROVIDER=antigravity_cli。")

        with st.expander("＋ 新建小说项目"):
            with st.form("new-project"):
                name = st.text_input("项目名称")
                description = st.text_area("一句话故事")
                genre = st.text_input("类型", placeholder="悬疑、都市、奇幻...")
                tone = st.text_input("基调", placeholder="冷峻、轻喜、热血...")
                pov = st.selectbox("视角", ["第三人称", "第一人称", "多视角"])
                target_words = st.number_input("目标字数", min_value=0, value=300000, step=10000)
                if st.form_submit_button("创建并进入", type="primary") and name:
                    project = st.session_state.project_manager.create_project(
                        name,
                        description,
                        {
                            "genre": genre,
                            "tone": tone,
                            "pov": pov,
                            "target_words": int(target_words),
                        },
                    )
                    st.session_state.current_project = project
                    st.rerun()

        st.markdown("### 项目")
        projects = st.session_state.project_manager.list_projects()
        if not projects:
            st.caption("还没有项目")
        for item in projects:
            chapters = item.get("chapters") or []
            words = sum((chapter or {}).get("word_count", 0) or 0 for chapter in chapters)
            selected = (st.session_state.current_project or {}).get("id") == item.get("id")
            label = f"{'●' if selected else '○'} {item.get('name')}\n\n{len(chapters)}章 · {words:,}字"
            if st.button(label, key=f"project-{item.get('id')}", use_container_width=True):
                st.session_state.current_project = st.session_state.project_manager.get_project(item["id"])
                st.rerun()


init_session_state()
render_sidebar()

if not st.session_state.current_project:
    st.markdown(
        """
        <div class="hero"><div class="eyebrow">Long-form fiction operating system</div>
        <h1>先做决策，再让 AI 写正文</h1>
        <p>把设定、剧情选择、章节规划、状态回写和人工审核放进同一个闭环。</p></div>
        """,
        unsafe_allow_html=True,
    )
    feature_cols = st.columns(4)
    features = [
        ("01", "设定与规则", "项目规则按大纲、规划、写作和审校分域注入。"),
        ("02", "三种规划", "指令、方向卡、对话共创，先确定章节决策。"),
        ("03", "状态账本", "人物、关系、时间、地点、伏笔只在审核后晋升。"),
        ("04", "质量闭环", "连续性、人物、节奏、兑现和文风同步评分。"),
    ]
    for column, (number, title, body) in zip(feature_cols, features):
        with column:
            st.markdown(
                f"<div class='story-card'><div class='eyebrow'>{number}</div><h4>{title}</h4><p class='muted'>{body}</p></div>",
                unsafe_allow_html=True,
            )
    st.stop()

project_id = st.session_state.current_project["id"]
project = refresh_project(project_id, rerun=False)
chapters = sorted(project.get("chapters") or [], key=lambda item: (item or {}).get("number", 0))
pending = pending_batches(project)
total_words = sum((chapter or {}).get("word_count", 0) or 0 for chapter in chapters)
open_threads = [thread for thread in (project.get("story_threads") or []) if (thread or {}).get("status", "open") != "resolved"]

st.markdown(
    f"""
    <div class="hero"><div class="eyebrow">Current project</div>
    <h1>{safe_text(project.get('name'))}</h1><p>{safe_text(project.get('description') or '尚未填写一句话故事')}</p></div>
    """,
    unsafe_allow_html=True,
)
metric_cols = st.columns(5)
metric_cols[0].metric("正式章节", len(chapters))
metric_cols[1].metric("总字数", f"{total_words:,}")
metric_cols[2].metric("待审批次", len(pending))
metric_cols[3].metric("开放故事线", len(open_threads))
metric_cols[4].metric("连续性实体", len(project.get("entities") or []))

tabs = st.tabs([
    "驾驶舱",
    "设定与规则",
    "故事线",
    "章节规划",
    "正文与审校",
    "连续性账本",
    "项目",
])

with tabs[0]:
    st.subheader("创作驾驶舱")
    workflow = project.get("workflow") or {}
    current_stage = workflow.get("stage", "foundation")
    stage_order = ["foundation", "outline", "planning", "drafting", "review"]
    stage_cols = st.columns(len(stage_order))
    for column, stage in zip(stage_cols, stage_order):
        css = "stage active" if stage == current_stage else "stage"
        column.markdown(f"<div class='{css}'>{STAGE_LABELS[stage]}</div>", unsafe_allow_html=True)
    st.info(f"**下一步：** {workflow.get('next_action') or '完善创作设定'}")

    left, right = st.columns([3, 2])
    with left:
        st.markdown("### 当前风险")
        if pending:
            for batch in pending:
                status = batch.get("status", "draft")
                st.write(f"- {batch.get('id')} · 第{batch.get('chapter_start')}-{batch.get('chapter_end')}章 · {status}")
        elif open_threads:
            for thread in open_threads[-6:]:
                st.write(f"- {thread.get('title')} · {thread.get('status', 'open')}")
        else:
            st.success("没有待审草稿或未闭合故事线。")
    with right:
        st.markdown("### 最近质量")
        reports = project.get("quality_reports") or []
        if reports:
            latest = reports[-1]
            st.caption(f"第{latest.get('chapter_number')}章")
            render_scores(latest.get("scores") or {}, "dashboard")
            if latest.get("summary"):
                st.warning(latest["summary"])
        else:
            st.caption("首章审核通过后开始积累质量趋势。")

with tabs[1]:
    st.subheader("设定工坊")
    profile = project.get("project_profile") or {}
    with st.form("project-foundation"):
        top_cols = st.columns(4)
        genre = top_cols[0].text_input("类型", value=profile.get("genre", ""))
        tone = top_cols[1].text_input("基调", value=profile.get("tone", ""))
        pov_options = ["第三人称", "第一人称", "多视角"]
        pov_value = profile.get("pov", "第三人称")
        pov = top_cols[2].selectbox("视角", pov_options, index=pov_options.index(pov_value) if pov_value in pov_options else 0)
        target_words = top_cols[3].number_input("目标字数", min_value=0, value=int(profile.get("target_words", 0) or 0), step=10000)
        theme = st.text_input("核心主题", value=profile.get("theme", ""))
        creative_direction = st.text_area("创作方向与边界", value=profile.get("creative_direction", ""), height=90)
        world_view = st.text_area("世界观", value=project.get("world_view", ""), height=150)
        synopsis = st.text_area("全书主线", value=project.get("synopsis", ""), height=150)
        characters = st.text_area("初始人物", value=project.get("characters", ""), height=150)
        if st.form_submit_button("保存设定", type="primary"):
            st.session_state.project_manager.update_project(project_id, {
                "project_profile": {
                    "genre": genre,
                    "tone": tone,
                    "pov": pov,
                    "target_words": int(target_words),
                    "theme": theme,
                    "creative_direction": creative_direction,
                },
                "world_view": world_view,
                "synopsis": synopsis,
                "characters": characters,
                "workflow": {"stage": "outline", "next_action": "生成或完善分卷大纲"},
            })
            refresh_project(project_id)

    st.divider()
    st.subheader("规则中心")
    st.caption("规则会按作用域注入相应 Agent；关闭后立即停止生效。")
    with st.form("add-rule"):
        rule_cols = st.columns([2, 1, 1])
        rule_name = rule_cols[0].text_input("规则名称")
        scope_label = rule_cols[1].selectbox("作用域", list(SCOPE_LABELS))
        priority = rule_cols[2].number_input("优先级", 1, 100, 50)
        rule_content = st.text_area("规则内容", placeholder="例如：战斗场景必须先建立空间关系，再写动作结果。")
        if st.form_submit_button("添加规则") and rule_name and rule_content:
            st.session_state.project_manager.upsert_rule(project_id, {
                "name": rule_name,
                "scope": SCOPE_LABELS[scope_label],
                "priority": int(priority),
                "content": rule_content,
                "enabled": True,
            })
            refresh_project(project_id)

    rules = project.get("rules") or []
    if rules:
        for rule in sorted(rules, key=lambda item: int((item or {}).get("priority", 50)), reverse=True):
            with st.expander(f"{rule.get('name')} · {rule.get('scope')} · P{rule.get('priority', 50)}"):
                enabled = st.toggle("启用", value=rule.get("enabled", True), key=f"rule-enabled-{rule.get('id')}")
                st.write(rule.get("content"))
                action_cols = st.columns([1, 4])
                if enabled != rule.get("enabled", True):
                    st.session_state.project_manager.set_rule_enabled(project_id, rule["id"], enabled)
                    refresh_project(project_id)
                if action_cols[0].button("删除", key=f"delete-rule-{rule.get('id')}"):
                    st.session_state.project_manager.delete_rule(project_id, rule["id"])
                    refresh_project(project_id)
    else:
        st.caption("尚未添加项目规则。")

with tabs[2]:
    st.subheader("故事线与章节骨架")
    outlines = project.get("volume_outlines") or []
    if not outlines:
        with st.form("first-outline"):
            outline_request = st.text_area("第一卷要求", placeholder="主线目标、章节数、核心冲突、结尾状态...")
            if st.form_submit_button("生成第一卷大纲", type="primary") and outline_request:
                with st.spinner("正在结合设定和规则规划全卷..."):
                    st.session_state.orchestrator.generate_volume_outline(project_id, outline_request)
                refresh_project(project_id)
    else:
        for index, outline in enumerate(outlines):
            with st.expander(f"第{index + 1}卷 · {(outline or {}).get('volume_name') or '未命名'}", expanded=index == len(outlines) - 1):
                st.write(f"**核心冲突：** {(outline or {}).get('core_conflict') or ''}")
                structure = (outline or {}).get("structure") or {}
                st.write(f"开端：{structure.get('beginning', '')}")
                st.write(f"发展：{structure.get('development', '')}")
                st.write(f"高潮：{structure.get('climax', '')}")
                st.write(f"收束：{structure.get('ending_suspense', '')}")
                rows = [
                    {
                        "章": item.get("chapter_number"),
                        "标题": item.get("title"),
                        "梗概": item.get("summary"),
                    }
                    for item in ((outline or {}).get("chapter_summaries") or [])
                ]
                if rows:
                    st.dataframe(rows, hide_index=True, use_container_width=True)
        with st.form("next-outline"):
            next_outline_request = st.text_area("后续分卷要求")
            if st.form_submit_button("生成下一卷") and next_outline_request:
                with st.spinner("正在承接前文和状态账本生成下一卷..."):
                    st.session_state.orchestrator.generate_volume_outline(project_id, next_outline_request)
                refresh_project(project_id)

    st.divider()
    st.markdown("### 七要素故事节点")
    beats = project.get("story_beats") or []
    if beats:
        rows = []
        for beat in beats:
            rows.append({
                "章": beat.get("chapter_number"),
                "节点": beat.get("title"),
                "欲望": beat.get("desire", ""),
                "阻碍": beat.get("obstacle", ""),
                "转折": beat.get("turn", ""),
                "结果": beat.get("result", ""),
                "状态": beat.get("status", "planned"),
            })
        st.dataframe(rows, hide_index=True, use_container_width=True)
    else:
        st.caption("章节规划生成后，故事节点会自动进入这里。")

    with st.expander("手动添加故事节点"):
        with st.form("manual-beat"):
            beat_chapter = st.number_input("章节", min_value=1, value=next_chapter_number(project))
            beat_title = st.text_input("节点标题")
            beat_cols = st.columns(2)
            desire = beat_cols[0].text_input("人物欲望")
            obstacle = beat_cols[1].text_input("核心阻碍")
            action = st.text_area("行动")
            turn = st.text_area("转折")
            result = st.text_area("结果与钩子")
            if st.form_submit_button("保存节点") and beat_title:
                st.session_state.project_manager.upsert_story_beat(project_id, {
                    "chapter_number": int(beat_chapter),
                    "title": beat_title,
                    "desire": desire,
                    "obstacle": obstacle,
                    "action": action,
                    "turn": turn,
                    "result": result,
                })
                refresh_project(project_id)

with tabs[3]:
    st.subheader("章节决策室")
    target_default = next_chapter_number(project)
    target_chapter = int(st.number_input("目标章节", min_value=1, value=target_default, step=1, key="planning-target"))
    summary = chapter_outline_summary(project, target_chapter)
    if summary:
        st.info(f"**卷级梗概：** {summary}")
    else:
        st.warning("当前章没有卷级梗概；仍可规划，但建议先补齐大纲。")

    mode = st.radio("规划模式", ["指令规划", "方向卡", "对话共创"], horizontal=True)
    if mode == "指令规划":
        with st.form("instruction-plan"):
            instruction = st.text_area("本章指令", placeholder="承接点、必须发生的事件、禁止事项、结尾状态...")
            if st.form_submit_button("生成详细章节规划", type="primary"):
                with st.spinner("正在生成七要素故事节点和场景级规划..."):
                    st.session_state.orchestrator.generate_chapter_plan(
                        project_id,
                        target_chapter,
                        feedback=instruction,
                        planning_mode="instruction",
                    )
                refresh_project(project_id)

    elif mode == "方向卡":
        card_instruction = st.text_area("抽卡偏好", placeholder="例如：更悬疑、不要新增角色、必须回收某伏笔...")
        if st.button("生成三个不同方向", type="primary"):
            with st.spinner("正在推演三个可行方向..."):
                st.session_state.orchestrator.generate_direction_cards(project_id, target_chapter, card_instruction)
            refresh_project(project_id)

        cards = (project.get("direction_cards") or {}).get(str(target_chapter), [])
        if cards:
            card_cols = st.columns(3)
            for column, card in zip(card_cols, cards):
                with column:
                    st.markdown(
                        f"<div class='story-card'><div class='eyebrow'>{card.get('id')}</div>"
                        f"<h4>{safe_text(card.get('title'))}</h4><p><b>冲突</b> {safe_text(card.get('conflict'))}</p>"
                        f"<p><b>转折</b> {safe_text(card.get('turn'))}</p><p><b>兑现</b> {safe_text(card.get('payoff'))}</p>"
                        f"<p><b>钩子</b> {safe_text(card.get('hook'))}</p></div>",
                        unsafe_allow_html=True,
                    )
                    if st.button("选择并生成规划", key=f"choose-{target_chapter}-{card.get('id')}", use_container_width=True):
                        with st.spinner("正在把所选方向展开成章节规划..."):
                            st.session_state.orchestrator.select_direction_and_plan(
                                project_id, target_chapter, card["id"], card_instruction
                            )
                        refresh_project(project_id)

    else:
        history = (project.get("planning_sessions") or {}).get(str(target_chapter), [])
        for message in history:
            with st.chat_message(message.get("role", "user")):
                st.write(message.get("content", ""))
        with st.form("dialog-message", clear_on_submit=True):
            message = st.text_area("和剧情顾问讨论", placeholder="提出想法、疑问或取舍。顾问会分析因果和后续代价。")
            if st.form_submit_button("发送") and message:
                with st.spinner("剧情顾问正在推演..."):
                    st.session_state.orchestrator.discuss_chapter(project_id, target_chapter, message)
                refresh_project(project_id)
        dialog_cols = st.columns(2)
        if dialog_cols[0].button("整理讨论并生成规划", type="primary", use_container_width=True):
            try:
                with st.spinner("正在把共创讨论整理成可执行规划..."):
                    st.session_state.orchestrator.finalize_discussion_plan(project_id, target_chapter)
                refresh_project(project_id)
            except ValueError as exc:
                st.error(str(exc))
        if dialog_cols[1].button("清空本章讨论", use_container_width=True):
            st.session_state.orchestrator.clear_planning_session(project_id, target_chapter)
            refresh_project(project_id)

    plans = [plan for plan in (project.get("chapter_outlines") or []) if (plan or {}).get("chapter_number") == target_chapter]
    if plans:
        plan = plans[-1]
        st.divider()
        st.markdown(f"### 已保存规划 · {plan.get('planning_mode', 'instruction')}")
        st.write(f"**目标：** {plan.get('chapter_objective', '')}")
        st.write("**场景：**", plan.get("main_scenes") or [])
        st.write("**关键事件：**", plan.get("key_events") or [])
        st.write("**伏笔与回收：**", plan.get("foreshadowing_and_callbacks") or [])
        st.write(f"**结尾：** {plan.get('ending_hook', '')}")

with tabs[4]:
    st.subheader("正文工坊")
    plans = sorted(
        project.get("chapter_outlines") or [],
        key=lambda item: (item or {}).get("chapter_number", 0),
        reverse=True,
    )
    if plans:
        selected_index = st.selectbox(
            "选择已确认的章节规划",
            range(len(plans)),
            format_func=lambda index: (
                f"第{plans[index].get('chapter_number')}章 · "
                f"{plans[index].get('chapter_title') or '未命名'} · {plans[index].get('planning_mode', 'instruction')}"
            ),
        )
        selected_plan = plans[selected_index]
        if st.button("按此规划生成待审正文", type="primary", use_container_width=True):
            with st.spinner("正在写作、审校并提取状态变更；请稍候..."):
                result = st.session_state.orchestrator.write_chapter(project_id, chapter_plan=selected_plan)
            st.session_state.last_generated = [result["chapter"]]
            refresh_project(project_id)
    else:
        st.info("请先在“章节规划”中确认一个章节决策。")

    with st.expander("实验性批量模式"):
        st.warning("批量模式会连续生成三章，效率高但人工决策密度较低；关键章节建议使用单章闭环。")
        if st.button("连续生成三章待审草稿"):
            with st.spinner("正在连续生成三章并传递草稿状态..."):
                payload = st.session_state.orchestrator.write_three_chapters(project_id)
            st.session_state.last_generated = [item["chapter"] for item in payload.get("results", [])]
            refresh_project(project_id)

    if st.session_state.last_generated:
        st.markdown("### 最近生成")
        for chapter in st.session_state.last_generated:
            with st.expander(f"第{chapter.get('number')}章 · {chapter.get('title')}"):
                st.markdown(chapter.get("content") or "")

    st.divider()
    st.subheader("人工审校门")
    render_review_center(project_id, project)

    st.divider()
    st.subheader("正式章节库")
    if chapters:
        chapter_index = st.selectbox(
            "选择正式章节",
            range(len(chapters)),
            format_func=lambda index: f"第{chapters[index].get('number')}章 · {chapters[index].get('title') or '未命名'}",
            key="approved-chapter-reader",
        )
        approved_chapter = chapters[chapter_index]
        with st.expander("阅读正文"):
            st.markdown(approved_chapter.get("content") or "")
        with st.form("rewrite-approved-chapter"):
            approved_feedback = st.text_area("生成重写草稿", placeholder="正式章节不会被直接覆盖；新版本仍需经过审核。")
            if st.form_submit_button("生成本章待审重写版"):
                with st.spinner("正在生成重写版并重新审校..."):
                    result = st.session_state.orchestrator.write_chapter(
                        project_id,
                        target_chapter_num=approved_chapter.get("number"),
                        feedback=approved_feedback,
                    )
                st.session_state.last_generated = [result["chapter"]]
                refresh_project(project_id)
    else:
        st.caption("还没有审核通过的正式章节。")

with tabs[5]:
    st.subheader("连续性账本")
    ledger_tabs = st.tabs(["实体状态", "人物关系", "时间线", "故事线索", "记忆", "质量报告"])
    with ledger_tabs[0]:
        entities = project.get("entities") or []
        if entities:
            st.dataframe([
                {
                    "类型": item.get("type"),
                    "名称": item.get("name"),
                    "当前状态": item.get("state"),
                    "首次出现": item.get("first_chapter"),
                    "最近更新": item.get("last_chapter"),
                }
                for item in entities
            ], hide_index=True, use_container_width=True)
        else:
            st.caption("审核通过首章后自动建立实体账本。")
    with ledger_tabs[1]:
        relationships = project.get("relationships") or []
        if relationships:
            st.dataframe([
                {
                    "角色A": item.get("source"),
                    "角色B": item.get("target"),
                    "关系": item.get("type"),
                    "说明": item.get("description") or item.get("change"),
                    "更新章": item.get("last_chapter"),
                }
                for item in relationships
            ], hide_index=True, use_container_width=True)
        else:
            st.caption("暂无已确认关系变化。")
    with ledger_tabs[2]:
        timeline = project.get("timeline") or []
        if timeline:
            st.dataframe([
                {
                    "章": item.get("chapter_number"),
                    "时间": item.get("time") or item.get("time_label"),
                    "地点": item.get("location"),
                    "人物": ", ".join(item.get("characters") or []),
                    "事件": item.get("event") or item.get("description"),
                }
                for item in timeline
            ], hide_index=True, use_container_width=True)
        else:
            st.caption("暂无已确认时间事件。")
    with ledger_tabs[3]:
        threads = project.get("story_threads") or []
        if threads:
            st.dataframe(threads, hide_index=True, use_container_width=True)
        else:
            st.caption("暂无开放或已回收线索。")
    with ledger_tabs[4]:
        memory_manager = MemoryManager(project_id)
        memories = memory_manager.get_all_memories()
        for memory in reversed(memories):
            metadata = memory.get("metadata") or {}
            st.markdown(
                f"<div class='ledger'><b>{memory.get('type')}</b> · 第{metadata.get('chapter', '?')}章<br>"
                f"{safe_text(memory.get('content'))}</div>",
                unsafe_allow_html=True,
            )
        with st.form("manual-memory"):
            memory_type = st.selectbox("类型", ["protagonist_status", "character", "relationship", "item", "plot", "setting", "general"])
            memory_content = st.text_area("手动记忆")
            if st.form_submit_button("写入正式记忆") and memory_content:
                memory_manager.add_memory(memory_type, memory_content, {"source": "manual"})
                st.rerun()
    with ledger_tabs[5]:
        reports = project.get("quality_reports") or []
        if reports:
            for report in reversed(reports):
                st.markdown(f"#### 第{report.get('chapter_number')}章")
                render_scores(report.get("scores") or {}, f"report-{report.get('chapter_number')}")
                if report.get("summary"):
                    st.write(report["summary"])
        else:
            st.caption("暂无正式质量报告。")

with tabs[6]:
    st.subheader("项目与数据")
    info_cols = st.columns(4)
    info_cols[0].metric("创建", str(project.get("created_at", ""))[:10])
    info_cols[1].metric("更新", str(project.get("updated_at", ""))[:10])
    info_cols[2].metric("审核记录", len(project.get("reviews") or []))
    info_cols[3].metric("规则", len(project.get("rules") or []))

    st.markdown("### 审核历史")
    for review in reversed(project.get("reviews") or []):
        with st.expander(f"{review.get('batch_id')} · 第{review.get('chapter_start')}-{review.get('chapter_end')}章"):
            st.write(review.get("feedback") or "无反馈")
            if review.get("suggestions"):
                st.write(review["suggestions"])
            if review.get("forced_approval"):
                st.warning("该批次为强制通过。")

    export_data = json.dumps(project, ensure_ascii=False, indent=2)
    st.download_button(
        "导出完整项目 JSON",
        export_data,
        file_name=f"{project.get('name', 'novel')}.json",
        mime="application/json",
    )
    if st.button("从磁盘重新加载"):
        refresh_project(project_id)

    with st.expander("章节与大纲维护"):
        st.warning("以下操作会直接修改本地正式数据，请先导出 JSON 备份。")
        if chapters:
            delete_chapter_index = st.selectbox(
                "要删除的正式章节",
                range(len(chapters)),
                format_func=lambda index: f"第{chapters[index].get('number')}章 · {chapters[index].get('title') or '未命名'}",
                key="delete-chapter-select",
            )
            if st.button("删除所选正式章节", key="delete-approved-chapter"):
                st.session_state.project_manager.delete_chapter(
                    project_id, chapters[delete_chapter_index].get("number")
                )
                refresh_project(project_id)
        outlines_for_delete = project.get("volume_outlines") or []
        if outlines_for_delete:
            delete_outline_index = st.selectbox(
                "要删除的分卷大纲",
                range(len(outlines_for_delete)),
                format_func=lambda index: f"第{index + 1}卷 · {(outlines_for_delete[index] or {}).get('volume_name') or '未命名'}",
                key="delete-outline-select",
            )
            if st.button("删除所选分卷大纲", key="delete-volume-outline"):
                st.session_state.project_manager.delete_volume_outline(project_id, delete_outline_index)
                refresh_project(project_id)

st.caption("Story Studio v3 · 决策 → 规划 → 正文 → 审校 → 状态回写")
