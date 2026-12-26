import streamlit as st
import sys
import os

# 親フォルダ（kanji_puzzle）をパスに追加する
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main.style import apply_style
from screens import title, question_select, question, answer, evaluation, flow

apply_style()

# 評価実験専用のURL（?mode=evaluation）で開いたときは、評価実験の流れの開始の画面から始める
if "page" not in st.session_state:
    st.session_state.page = "flow_start" if flow.is_evaluation_url() else "title"

# ヘッダー（タイトルと右上のボタン）は、各画面の部品の中で表示する
if st.session_state.page == "title":
    title.show()
elif st.session_state.page == "question_select":
    question_select.show()
elif st.session_state.page == "question":
    question.show()
elif st.session_state.page == "answer":
    answer.show()
elif st.session_state.page == "evaluation":
    evaluation.show()
elif st.session_state.page == "survey":
    evaluation.show_survey()
elif st.session_state.page == "flow_start":
    flow.show_start()
elif st.session_state.page == "flow_intro":
    flow.show_intro()
elif st.session_state.page == "flow_pick":
    flow.show_pick()
elif st.session_state.page == "flow_extra":
    flow.show_extra()
elif st.session_state.page == "flow_free":
    flow.show_free()
elif st.session_state.page == "flow_end":
    flow.show_end()
