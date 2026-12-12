"""今日学习：使用 Streamlit 会话状态管理一个轻量学习清单。"""

from datetime import datetime, timedelta, timezone
import re
from uuid import uuid4

import streamlit as st


MAX_NAME_LENGTH = 40
MAX_MINUTES = 1440
DEFAULT_MINUTES = 25


def initialize_state():
    """只在首次进入时创建数据，普通交互导致的重跑不会清空任务。"""
    defaults = {
        "tasks": [], "editing_task_id": None,
        "add_name": "", "add_minutes": DEFAULT_MINUTES,
        "add_error": None, "edit_error": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def validate_task(name, minutes):
    """添加和修改共用校验；失败时保留原来的输入和任务。"""
    if not name.strip():
        return "请先输入任务名称。"
    if len(name.strip()) > MAX_NAME_LENGTH:
        return f"任务名称不能超过 {MAX_NAME_LENGTH} 个字。"
    if type(minutes) is not int or not 1 <= minutes <= MAX_MINUTES:
        return f"学习时长请输入 1～{MAX_MINUTES} 之间的整数。"
    return None


def find_task(task_id):
    return next((task for task in st.session_state.tasks if task["id"] == task_id), None)


def add_task():
    name = st.session_state.add_name.strip()
    minutes = st.session_state.add_minutes
    st.session_state.add_error = validate_task(name, minutes)
    if st.session_state.add_error:
        return
    st.session_state.tasks.append(
        {"id": uuid4().hex, "name": name, "minutes": minutes, "completed": False}
    )
    st.session_state.add_name = ""
    st.session_state.add_minutes = DEFAULT_MINUTES
    st.session_state.notice = "已添加任务，开始积累今天的小进步吧。"


def toggle_task(task_id):
    task = find_task(task_id)
    if task is not None:
        task["completed"] = st.session_state[f"done_{task_id}"]


def start_edit(task_id):
    task = find_task(task_id)
    if task is not None:
        st.session_state.editing_task_id = task_id
        st.session_state.edit_name = task["name"]
        st.session_state.edit_minutes = task["minutes"]
        st.session_state.edit_error = None


def cancel_edit():
    st.session_state.editing_task_id = None
    st.session_state.edit_error = None


def save_task():
    name = st.session_state.edit_name.strip()
    minutes = st.session_state.edit_minutes
    st.session_state.edit_error = validate_task(name, minutes)
    if st.session_state.edit_error:
        return
    task = find_task(st.session_state.editing_task_id)
    if task is not None:
        task.update(name=name, minutes=minutes)
        st.session_state.notice = "任务已更新。"
    cancel_edit()


def delete_task(task_id):
    st.session_state.tasks = [task for task in st.session_state.tasks if task["id"] != task_id]
    if st.session_state.editing_task_id == task_id:
        cancel_edit()
    st.session_state.pop(f"done_{task_id}", None)
    st.session_state.notice = "任务已删除。"


def calculate_summary(tasks):
    """统计始终从任务列表计算，不额外保存容易过期的计数器。"""
    total_minutes = sum(task["minutes"] for task in tasks)
    completed_tasks = [task for task in tasks if task["completed"]]
    completed_minutes = sum(task["minutes"] for task in completed_tasks)
    return {
        "count": len(tasks), "completed_count": len(completed_tasks),
        "total_minutes": total_minutes, "completed_minutes": completed_minutes,
        "count_rate": len(completed_tasks) / len(tasks) if tasks else 0.0,
        "time_rate": completed_minutes / total_minutes if total_minutes else 0.0,
    }


def apply_styles():
    # CSS 只负责外观；所有按钮、表单和进度条仍是原生 Streamlit 控件。
    st.html("""
    <style>
      .stApp {
        --ink: #182438;
        --secondary-ink: #424f60;
        --completed-ink: #06594e;
        --teal: #075f55;
        --edge: #657688;
        --focus: #006b60;
        color-scheme: light;
        background: #f5f7f8; color: var(--ink);
      }
      .stMainBlockContainer { max-width: 1140px; padding: 2.3rem 2rem 3rem; }
      .stMain :is(h1, h2, h3, p, input, strong, .eyebrow, .session-note,
                  [data-testid="stMetricValue"]) {
        font-family: "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
      }
      h1, h2, h3, p { overflow-wrap: anywhere; }
      .stMain :is(h2, h3) { color: var(--ink); font-size: 1.25rem; }
      /* Streamlit 默认对说明文字整体降低透明度，需先恢复不透明再设置字色。 */
      .stMain [data-testid="stCaptionContainer"] { opacity: 1; }
      .stMain [data-testid="stCaptionContainer"] p {
        color: var(--secondary-ink); font-size: 1rem; line-height: 1.6; text-wrap: pretty; }
      .stMain :is([data-testid="stProgress"], [data-testid="stWidgetLabel"]) p {
        color: var(--ink); font-size: 1rem; font-weight: 600; }
      [data-testid="stHeader"] { background: transparent; }
      [data-testid="stToolbar"],
      [data-testid="InputInstructions"] > span:first-child { display: none; }
      .hero { position: relative; overflow: hidden; padding: 2rem 2.2rem;
        margin-bottom: .6rem; border-radius: 22px; background: #103e3a; color: #fff; }
      .hero:after { content: ""; position: absolute; width: 220px; height: 220px;
        border: 42px solid #ffffff09; border-radius: 50%; right: -55px; top: -95px;
        pointer-events: none; }
      .hero .eyebrow { color: #c5f4e9; font-size: .9375rem; letter-spacing: .05em; }
      .hero h1 { color: #fff; font-size: 2.25rem; padding: .45rem 0 .6rem;
        margin: 0; line-height: 1.3; }
      .hero p { color: #f2faf8; margin: 0; font-size: 1rem; }
      [data-testid="stMetric"] { background: #fff; border: 1px solid #e2e9e7;
        border-radius: 16px; padding: 1.15rem 1.2rem; }
      .stMain [data-testid="stMetricLabel"] p {
        color: var(--secondary-ink); font-size: 1rem; font-weight: 500; }
      [data-testid="stMetricValue"] { font-size: 1.9rem; font-weight: 650;
        line-height: 1.4; font-variant-numeric: tabular-nums; color: var(--ink); }
      .st-key-progress_panel { background: #fff; border-radius: 16px;
        border: 1px solid #e2e9e7; padding: 1.1rem 1.25rem; margin: .2rem 0 1rem; }
      /* 显式配对轨道与填充，保留原生进度宽度和无障碍属性。 */
      .st-key-progress_panel [role="progressbar"] > div > div {
        background: #e1e7ec; outline: 1px solid var(--edge); }
      .st-key-progress_panel [role="progressbar"] > div > div > div {
        background: var(--teal); }
      .st-key-add_panel { background: #fff; border: 1px solid #e2e9e7;
        border-radius: 18px; padding: 1.35rem; }
      [class*="st-key-task_pending_"], [class*="st-key-task_done_"] {
        background: #fff; border-radius: 15px; border: 1px solid #e2e9e7;
        padding: 1rem 1.1rem; }
      [class*="st-key-task_done_"] { background: #edf6f2; border-color: #d2e8df; }
      .stMain [data-testid="stCheckbox"] p {
        color: var(--ink); font-size: 1rem; font-weight: 600; overflow-wrap: anywhere; }
      .stMain [class*="st-key-task_done_"] [data-testid="stCaptionContainer"] p {
        color: var(--completed-ink); font-weight: 600; }
      /* 浏览器可单独选内置主题。备用色只作用于清单控件，不覆盖整页的按钮和输入框。 */
      .st-key-workspace [data-baseweb="checkbox"] { align-items: flex-start; }
      .st-key-workspace [data-baseweb="checkbox"] > span {
        background-color: #fff; border: 2px solid var(--edge); box-shadow: none; }
      .st-key-workspace [data-baseweb="checkbox"]:hover > span {
        border-color: var(--teal); background-color: #daf3ec; }
      .st-key-workspace [data-baseweb="checkbox"]:has(:checked) > span {
        background-color: var(--teal); border-color: var(--teal); }

      .st-key-workspace :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"]) {
        background: #f8fafc; border: 1px solid var(--edge); min-height: 44px; }
      .st-key-workspace :is([data-baseweb="base-input"], [data-testid="stNumberInputContainer"] [data-baseweb="input"]) {
        background: transparent; }
      .st-key-workspace :is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"]):hover {
        border-color: var(--teal); }
      .st-key-workspace [data-baseweb="input"] input {
        background: transparent; color: var(--ink); caret-color: var(--ink);
        -webkit-text-fill-color: currentColor; }
      .st-key-workspace input::placeholder {
        color: var(--secondary-ink); -webkit-text-fill-color: currentColor; opacity: 1; }
      .st-key-workspace [data-testid="InputInstructions"] {
        color: var(--secondary-ink); opacity: 1; }
      .st-key-workspace [data-testid="stNumberInputContainer"] button {
        background: transparent; color: var(--ink); }
      .st-key-workspace [data-testid="stNumberInputContainer"] button:enabled:is(:hover, :focus) {
        background: #daf3ec; color: var(--ink); }
      .st-key-workspace [data-testid="stNumberInputContainer"] button:enabled:active {
        background: #bce5db; color: var(--ink); }
      .st-key-workspace [data-testid="stNumberInputContainer"] button svg {
        color: inherit; fill: currentColor; }

      .st-key-workspace button[kind] {
        --surface: #fff; --hover: #e9f5f1; --pressed: #d3ebe5;
        --label: var(--ink); --line: var(--edge);
        background: var(--surface); color: var(--label); border: 1px solid var(--line);
        min-height: 44px; border-radius: 10px; box-shadow: none; }
      .st-key-workspace button[kind="primaryFormSubmit"] {
        --surface: var(--teal); --hover: #064f47; --pressed: #103e3a;
        --label: #fff; --line: var(--teal); }
      .st-key-workspace [class*="st-key-delete_"] button[kind] {
        --surface: #fff2f2; --hover: #ffe4e4; --pressed: #ffd6d6;
        --label: #8c1931; --line: #b04958; }
      .st-key-workspace button[kind]:enabled:hover { background: var(--hover); }
      .st-key-workspace button[kind]:enabled:active { background: var(--pressed); }
      .st-key-workspace button[kind] :is(p, [data-testid="stIconMaterial"]) {
        color: inherit; -webkit-text-fill-color: currentColor; }
      .st-key-workspace :is(button:focus-visible, [data-testid="stTextInputRootElement"]:focus-within,
          [data-testid="stNumberInputContainer"]:focus-within, [data-baseweb="checkbox"]:has(:focus-visible) > span) {
        outline: 3px solid var(--focus); outline-offset: 2px; }
      .st-key-workspace :is(button:disabled, input:disabled, [data-baseweb="checkbox"]:has(:disabled) > span) {
        background-color: #e8edf2; color: #475569; -webkit-text-fill-color: currentColor;
        border-color: var(--edge); opacity: 1; cursor: not-allowed; }
      .st-key-workspace [data-baseweb="checkbox"]:has(:disabled:checked) > span {
        background-color: #475569; }

      .st-key-workspace [data-testid="stAlertContainer"], [data-testid="stToast"][data-baseweb="toast"] {
        background: #edf8f4; color: #064f47; }
      .st-key-workspace [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {
        background: #fff2f2; color: #8c1931; }
      .st-key-workspace [data-testid="stAlertContainer"] p, [data-testid="stToast"] p { color: inherit; }
      [data-testid="stToast"] svg[role="button"] { fill: #064f47; opacity: 1; }
      .empty-state { padding: 2.8rem 1.4rem; text-align: center; background: #fff;
        border: 1px dashed #cbdad5; border-radius: 18px; }
      .empty-state .symbol { font-size: 2rem; color: var(--teal); margin-bottom: .7rem; }
      .empty-state strong { display: block; color: var(--ink); margin-bottom: .5rem; }
      .empty-state p { color: var(--secondary-ink); font-size: .9375rem; margin: 0; }
      .st-key-edit_form { background: #f7faf8; border-radius: 12px; }
      .session-note { border-top: 1px solid #dde6e2; margin-top: 1.6rem;
        padding-top: 1rem; color: var(--secondary-ink); font-size: .9375rem; line-height: 1.7; }
      @media (max-width: 760px) {
        .stMainBlockContainer { padding: 1.4rem 1rem 2rem; }
        .hero { padding: 1.5rem; border-radius: 18px; }
        .hero h1 { font-size: 1.85rem; }
        .hero p { font-size: .9375rem; }
        .st-key-overview [data-testid="stHorizontalBlock"] { flex-wrap: wrap; gap: .7rem; }
        .st-key-overview [data-testid="stColumn"] {
          flex: 1 1 calc(50% - .7rem); width: calc(50% - .7rem) !important;
          min-width: calc(50% - .7rem) !important; }
        [data-testid="stMetric"] { padding: .85rem; }
        [data-testid="stMetricValue"] { font-size: clamp(1.2rem, 6vw, 1.5rem); }
        .st-key-progress_panel > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] { gap: 1rem; }
        .st-key-workspace > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] {
          flex-direction: column; gap: 1.5rem; }
        .st-key-workspace > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
          width: 100% !important; flex: 1 1 100%; min-width: 100%; }
        [class*="st-key-task_actions_"] [data-testid="stHorizontalBlock"],
        .st-key-edit_actions [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; gap: .6rem; }
        [class*="st-key-task_actions_"] [data-testid="stColumn"],
        .st-key-edit_actions [data-testid="stColumn"] {
          flex: 1 1 0; min-width: 0 !important; width: auto !important; }
        .st-key-add_panel { padding: 1.1rem; }
      }
      @media (max-width: 360px) {
        .hero h1 { font-size: 1.45rem; }
        .stMain [data-testid="stMetricLabel"] p { font-size: .9375rem; }
      }
      @media (prefers-reduced-motion: reduce) {
        *, *:before, *:after { transition: none !important; animation: none !important; }
      }
    </style>
    """)


def render_header():
    # Community Cloud 服务器可能使用 UTC，页面日期明确使用北京时间。
    today = datetime.now(timezone(timedelta(hours=8)))
    weekday = "一二三四五六日"[today.weekday()]
    st.html(f"""
      <section class="hero">
        <div class="eyebrow">今日学习 · {today.month} 月 {today.day} 日 · 星期{weekday}</div>
        <h1>把时间，留给成长。</h1>
        <p>从一个小任务开始，让今天的每一份专注都有迹可循。</p>
      </section>
    """)


def render_overview(summary):
    with st.container(key="overview"):
        columns = st.columns(4, gap="small")
        columns[0].metric("今日计划总时长", f'{summary["total_minutes"]} 分钟')
        columns[1].metric("已完成时长", f'{summary["completed_minutes"]} 分钟')
        columns[2].metric("任务数量完成率", f'{summary["count_rate"]:.1%}')
        columns[3].metric("学习时长完成率", f'{summary["time_rate"]:.1%}')
    with st.container(key="progress_panel"):
        count_column, time_column = st.columns(2, gap="large")
        with count_column:
            st.progress(summary["count_rate"], text="任务数量进度")
            st.caption(f'已完成 {summary["completed_count"]} / {summary["count"]} 项')
        with time_column:
            st.progress(summary["time_rate"], text="学习时长进度")
            st.caption(
                f'已完成 {summary["completed_minutes"]} / {summary["total_minutes"]} 分钟'
            )


def render_add_form():
    with st.container(key="add_panel"):
        st.subheader("添加学习任务")
        st.caption("把大目标拆成小步骤，一次专注一件事。")
        with st.form("add_form", border=False):
            st.text_input("任务名称", key="add_name", max_chars=MAX_NAME_LENGTH,
                          placeholder="例如：练习 Python 列表")
            st.number_input("计划学习时长（分钟）", min_value=1, max_value=MAX_MINUTES,
                            step=1, key="add_minutes")
            st.form_submit_button("添加任务", key="add_task", type="primary",
                                  icon=":material/add:", width="stretch", on_click=add_task)
            if st.session_state.add_error:
                st.error(st.session_state.add_error)
        st.caption(f"建议先专注 {DEFAULT_MINUTES} 分钟。")


def render_edit_form():
    with st.form("edit_form"):
        st.markdown("**编辑任务**")
        st.text_input("任务名称", key="edit_name", max_chars=MAX_NAME_LENGTH)
        st.number_input("计划学习时长（分钟）", min_value=1, max_value=MAX_MINUTES,
                        step=1, key="edit_minutes")
        with st.container(key="edit_actions"):
            save_column, cancel_column = st.columns(2)
            save_column.form_submit_button("保存修改", key="save_task", type="primary",
                                           width="stretch", on_click=save_task)
            cancel_column.form_submit_button("取消", key="cancel_edit",
                                             width="stretch", on_click=cancel_edit)
        if st.session_state.edit_error:
            st.error(st.session_state.edit_error)


def render_task(task):
    task_id = task["id"]
    status = "done" if task["completed"] else "pending"
    with st.container(key=f"task_{status}_{task_id}"):
        checkbox_key = f"done_{task_id}"
        if checkbox_key not in st.session_state:
            st.session_state[checkbox_key] = task["completed"]
        # 任务名按文字显示，避免 Markdown 符号改变用户输入的含义。
        label = re.sub(r"([\\`*_{}\[\]()#+\-.!|>])", r"\\\1", task["name"])
        st.checkbox(label, key=checkbox_key, on_change=toggle_task, args=(task_id,))
        st.caption(f'{task["minutes"]} 分钟 · {"已完成" if task["completed"] else "待学习"}')
        with st.container(key=f"task_actions_{task_id}"):
            edit_column, delete_column = st.columns(2, gap="small")
            edit_column.button("编辑", key=f"edit_{task_id}", icon=":material/edit:",
                               width="stretch", on_click=start_edit, args=(task_id,))
            delete_column.button("删除", key=f"delete_{task_id}", icon=":material/delete:",
                                 width="stretch", on_click=delete_task, args=(task_id,))
        if st.session_state.editing_task_id == task_id:
            render_edit_form()


def render_task_list(summary):
    st.subheader("我的任务清单")
    st.caption(f'共 {summary["count"]} 项任务 · 还有 {summary["count"] - summary["completed_count"]} 项待完成')
    if not st.session_state.tasks:
        st.html("""
          <div class="empty-state">
            <div class="symbol" aria-hidden="true">✧</div>
            <strong>今天的进步，从这里开始</strong>
            <p>添加第一个学习任务，为自己留一段专注的时间。</p>
          </div>
        """)
        return
    if summary["completed_count"] == summary["count"]:
        st.success("今天的任务全部完成了！记得给努力的自己一点奖励。", icon="🎉")
    for task in st.session_state.tasks:
        render_task(task)


def main():
    st.set_page_config(page_title="今日学习 · 学习任务管理", page_icon="🌱", layout="wide")
    initialize_state()
    apply_styles()
    render_header()
    # 回调会先更新数据，再从这里重画页面，因此统计不会慢一拍。
    summary = calculate_summary(st.session_state.tasks)
    render_overview(summary)
    with st.container(key="workspace"):
        add_column, list_column = st.columns([1, 1.65], gap="large")
        with add_column:
            render_add_form()
        with list_column:
            render_task_list(summary)
    st.html("""
      <div class="session-note">
        任务仅保存在当前会话中，刷新或重新打开页面可能丢失。<br>
        已完成时长是勾选任务的计划时长之和，并非实际计时记录。
      </div>
    """)
    notice = st.session_state.pop("notice", None)
    if notice:
        st.toast(notice)


if __name__ == "__main__":
    main()
