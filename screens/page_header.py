"""評価実験専用のページ（Streamlit の部品で作っている画面）の上に出すもの

いちばん上に赤い字で「評価実験専用のページです」と出し、その下の右側に「遊び方」と「評価実験について」のボタンを出す。
赤い字は、評価実験専用のページすべてに出す（自由な1問の問題選択・問題・解答の画面は、実際のアプリと同じ見た目なので出さない）。
ボタンは問題画面などと同じヘッダーの部品（ui_common の makeHeader）を使い、押すと今の画面に重ねてカードを出す。
ロゴと「戻る」は出さない（評価実験の流れの途中は、タイトルなどへ戻らないため）。

出すページ：評価実験の流れの開始、候補を選ぶ、追加の確認、自由な1問の案内、終わり（flow.py）、解答を送信、アンケート（evaluation.py）
    今はすべてのページで赤い字あり（eval_only=False で出さないこともできる）
"""

import streamlit as st
from screens.ui_common import COMMON_CSS, COMMON_JS, about_data

EVAL_ONLY_TEXT = "評価実験専用のページです"

HTML = '<div class="root"></div>'

CSS = COMMON_CSS + """
.header { position: static; }
"""

JS = COMMON_JS + """
export default function(component) {
    const { parentElement, data } = component;
    const root = parentElement.querySelector(".root");
    root.innerHTML = "";
    if (data.text) root.appendChild(el("div", "eval-only", data.text));
    const buttons = [[ICON_HELP, "遊び方", () => openOverlay(root, "遊び方", helpBody())]];
    if (data.about) buttons.push(aboutButton(root, data.about, false));
    root.appendChild(makeHeader(null, buttons, false));
}
"""

page_header = st.components.v2.component("page_header", html=HTML, css=CSS, js=JS)


def show(eval_only=True):
    """ページのいちばん上に、赤い表示（eval_only が True のときだけ）と「遊び方」「評価実験について」のボタンを出す"""
    page_header(key="page_header", data={"text": EVAL_ONLY_TEXT if eval_only else "", "about": about_data()})
