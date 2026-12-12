import streamlit as st

st.set_page_config(page_title="部署练习", page_icon="☀")
st.title("今天的学习计划")
st.caption("GitHub 与 Streamlit 部署练习 · 使用虚构内容即可。")
task = st.text_input("想练习什么？", max_chars=40)
if st.button("生成计划", type="primary"):
    if task.strip():
        st.success(f"接下来 15 分钟，我要练习{task.strip()}。")
    else:
        st.warning("请先写下练习内容。")
