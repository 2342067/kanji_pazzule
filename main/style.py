import streamlit as st

# 全画面共通：Streamlitのヘッダーを消し、上の余白をなくし、下の余白を小さくする。部品同士の間隔も詰める
# 評価実験まわりのページの文章とボタンの見た目もここでそろえる
GLOBAL_CSS = """
header[data-testid="stHeader"] { display: none; }
[data-testid="stMainBlockContainer"] { padding-top: 0; padding-bottom: 1rem; }
[data-testid="stVerticalBlock"] { gap: 0.25rem; }
/* 入力欄の文字は16px以上にする（iPhone の Safari は、16pxより小さい入力欄を選ぶと画面を拡大するため） */
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea { font-size: 16px; }

/* ==== 評価実験まわりのページ（Streamlit の部品で作っている画面）の見た目 ==== */
/* 見出しは少し小さくする */
[data-testid="stHeading"] h3 { font-size: 22px; line-height: 1.4; padding: 16px 0 16px; }
/* 文章：1つの段落の中の行の間を詰める（段落と段落の間は Streamlit がもともと1行分あけている） */
[data-testid="stMarkdownContainer"] p { line-height: 1.5; }
/* 設問（evaluation.question）：前の設問との間をあける */
/* Streamlit は文章の枠の下を1rem詰める（段落の下の余白を打ち消すため）ので、設問の下にも1remの余白を付け、補足と重ならないようにする */
.eval-q { font-weight: bold; margin-top: 0.9rem; margin-bottom: 1rem; line-height: 1.6; }

/* ボタン：問題画面の「解答する」とそろえる。横幅いっぱい、角を丸く、太字
   主なボタン（type="primary"）は青、それ以外は白地に青い枠（遊び方の「閉じる」と同じ）。縦に並べ、間を少しあける */
[data-testid="stElementContainer"]:has(> [data-testid="stButton"]) { width: 100% !important; }
[data-testid="stButton"] { width: 100% !important; margin-top: 0.4rem; }
[data-testid="stButton"] button {
    width: 100%; min-height: 46px; border-radius: 999px; padding: 8px 12px; box-shadow: none;
}
[data-testid="stButton"] button p { font-size: 16px; font-weight: bold; letter-spacing: 0.1em; line-height: 1.4; }
[data-testid="stBaseButton-primary"] { background: #378ADD; border: 1px solid #378ADD; color: #fff; }
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primary"]:focus:not(:active) {
    background: #378ADD; border-color: #378ADD; color: #fff;
}
[data-testid="stBaseButton-primary"]:active { background: #2f77c0; border-color: #2f77c0; color: #fff; }
[data-testid="stBaseButton-secondary"] { background: #fff; border: 1px solid #378ADD; color: #185fa5; }
[data-testid="stBaseButton-secondary"]:hover, [data-testid="stBaseButton-secondary"]:focus:not(:active) {
    background: #fff; border-color: #378ADD; color: #185fa5;
}
[data-testid="stBaseButton-secondary"]:active { background: #e6f1fb; border-color: #378ADD; color: #185fa5; }

/* 評価実験の候補を選ぶボタン（1、2、3）：横1列に等分して並べ、問題選択の設問の四角と同じ形（角丸8px）にする */
.st-key-flow_pick_numbers { gap: 12px; margin-top: 0.6rem; }
.st-key-flow_pick_numbers [data-testid="stElementContainer"] { flex: 1 1 0; min-width: 0; }
.st-key-flow_pick_numbers [data-testid="stButton"] { margin-top: 0; }
.st-key-flow_pick_numbers [data-testid="stButton"] button { min-height: 56px; border-radius: 8px; }
.st-key-flow_pick_numbers [data-testid="stButton"] button p { font-size: 22px; letter-spacing: 0; }
"""


def apply_style():
    """全画面共通のCSSをページに入れる"""
    st.markdown(f"<style>{GLOBAL_CSS}</style>", unsafe_allow_html=True)
