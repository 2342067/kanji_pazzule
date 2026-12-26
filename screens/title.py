import streamlit as st
from screens.ui_common import APP_TITLE, COMMON_CSS, COMMON_JS, about_data

FIELDS = ["理科", "社会", "教養"]
# 熟語難度は教科によって段階の数が違う
#   教養：新聞での頻度による3段階
#   理科・社会：学校段階と頻度を組み合わせた2段階。番号は教養とそろえ、難しいを3にする（2は使わない）
DIFFICULTIES = {1: "やさしい", 2: "ふつう", 3: "難しい"}
TWO_LEVEL_DIFFICULTIES = {1: "やさしい", 3: "難しい"}
FIELD_DIFFICULTIES = {"理科": TWO_LEVEL_DIFFICULTIES, "社会": TWO_LEVEL_DIFFICULTIES, "教養": DIFFICULTIES}
WORD_COUNTS = {9: "小", 15: "中", 21: "大"}


def difficulties_of(field):
    """その教科で選べる熟語難度（番号: 文言）を返す"""
    return FIELD_DIFFICULTIES.get(field, DIFFICULTIES)

HTML = '<div class="root"></div>'

# 教科のボタンは番号マスと同じ枠（2px、角丸8px）の3等分。押すとすぐ問題選択へ進む
# 押した瞬間は青くなる（ui_common の pressable）
# 前回選んだ教科は、選択中の青と混ざらないよう、濃い灰色で少しへこんだ（押したあとの）見た目にする
# 画面の高さいっぱいを使い、上から「ロゴ」「教科のボタン」を間をあけて置く
# 間の比率は上から 3：2：4（ヘッダーとロゴの間：ロゴと教科の間：教科の下）。いちばん下は16pxだけあける
# 評価実験アンケートは評価実験の流れ（flow.py）の最後に入れたので、タイトル画面には出さない
CSS = COMMON_CSS + """
.title-page { display: flex; flex-direction: column; min-height: calc(100dvh - 24px); }
.title-page .gap { flex-basis: 16px; }
.title-page .title-logo { margin: 0; }
.options { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.opt {
    height: 48px; font-size: 17px; border-radius: 8px; border: 2px solid var(--gray-border);
    background: var(--bg); color: var(--fg); font-family: inherit;
}
/* 前回選んだ教科：濃い灰色の地と枠に、内側の影で押したあとの感じを出す */
.opt.last { background: #e2e2e2; border-color: #555; box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.18); }
/* 前回の教科でも、押した瞬間はほかと同じ青にする */
.opt.last.pressed { background: #e6f1fb; border-color: #378ADD; box-shadow: none; }
"""

JS = COMMON_JS + """
export default function(component) {
    const { parentElement, data, setTriggerValue } = component;
    const root = parentElement.querySelector(".root");
    root.innerHTML = "";
    const page = el("div", "title-page");
    root.appendChild(page);
    // 間をあける部品。grow は余った高さを分ける比率
    const gap = (grow) => {
        const g = el("div", "gap");
        g.style.flexGrow = grow;
        page.appendChild(g);
    };

    // ヘッダー：ロゴは出さず、右に「遊び方」。押すと今の画面に重ねて遊び方を出す
    // 評価実験の回答を送れる設定のときだけ、その左に「評価実験について」を出す（これも重ねて出す）
    const buttons = [[ICON_HELP, "遊び方", () => openOverlay(root, "遊び方", helpBody())]];
    // 評価実験の自由な1問（data.backToGuide）では、左端に「案内に戻る」を出す。並びきるよう、評価実験についてはスマホの幅でアイコンだけにする
    if (data.about) buttons.unshift(aboutButton(root, data.about, !!data.backToGuide));
    if (data.backToGuide) buttons.unshift([ICON_BACK, "案内に戻る", () => setTriggerValue("back_guide", true)]);
    page.appendChild(makeHeader(null, buttons, false));

    // タイトルロゴ：中央揃えで大きく出す
    gap(3);
    const logo = el("div", "title-logo");
    logo.innerHTML = TITLE_LOGO;
    page.appendChild(logo);

    // 教科のボタン（見出しなし）。押すとその教科の問題選択へ進む
    gap(2);
    const row = el("div", "options");
    data.fields.forEach(([value, text]) => {
        const b = el("button", "opt", text);
        b.type = "button";
        b.classList.toggle("last", data.field === value);
        pressable(b, true);
        b.addEventListener("click", () => setTriggerValue("pick", value));
        row.appendChild(b);
    });
    page.appendChild(row);

    gap(4);
    gap(0);
}
"""

title_screen = st.components.v2.component("title_screen", html=HTML, css=CSS, js=JS)


def show():
    from screens import flow   # flow が title を読み込むので、ここで読み込む
    result = title_screen(
        key="title_screen",
        data={
            "title": APP_TITLE,
            "fields": [[f, f] for f in FIELDS],
            "field": st.session_state.get("field"),
            "about": about_data(),
            "backToGuide": flow.is_free_step(),
        },
        on_pick_change=lambda: None,
        on_back_guide_change=lambda: None,
    )

    if result.pick is not None:
        # 前回と違う教科を選んだら、熟語難度と問題の大きさは未選択に戻す
        # （難度は教科によって段階も意味も違い、番号が同じでも別物のため。同じ教科なら前回の選択を残す）
        if result.pick != st.session_state.get("field"):
            st.session_state.difficulty = None
            st.session_state.word_count = None
        st.session_state.field = result.pick
        st.session_state.page = "question_select"
        st.rerun()

    # 評価実験の自由な1問で、案内を読み落としたときに案内の画面へ戻る
    if result.back_guide:
        st.session_state.page = "flow_free"
        st.rerun()
