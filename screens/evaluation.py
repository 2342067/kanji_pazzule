import unicodedata
from datetime import datetime, timedelta, timezone

import streamlit as st
from db.sheet import append_row
from screens import flow, page_header
from screens.question import question_info
from screens.title import difficulties_of

JST = timezone(timedelta(hours=9))

# ==== スプレッドシート ====
# 解答の記録（1問ごと）と、全体のアンケート（1人1回）は別のシートに書く。2つは名前で結びつける
# 評価実験の流れの開始の記録（得意度、選んだ教科）は、flow.py の「開始」シートに書く
# 解答シートの最後の3列は、評価実験の流れの情報（流れの外で解いた問題は「流れの外」）
# 流れの中で選び直した問題は、flow.py の「選び直し」シートに書く
ANSWER_SHEET = "解答"
ANSWER_HEADER = [
    "送信日時", "名前", "学年", "教科", "難度", "語数", "設問番号", "問題ID",
    "空欄の数", "正解数", "別解", "解答時間（秒）", "解答", "知らない熟語の数", "知らない熟語",
    "難度より難しい熟語の数", "難度より難しい熟語", "感じた難しさ",
    "表示の難度との比較",
    "段階", "何問目", "最初に選んだ教科",
]
SURVEY_SHEET = "アンケート"
SURVEY_HEADER = [
    "送信日時", "名前", "学年", "面白さ", "使いやすさ",
    "良かった点", "良かった点（その他）", "悪かった点", "悪かった点（その他）",
    "今後の利用", "改善案や要望、感想",
]

# ==== 選択肢 ====
GRADES = (
    [f"中学{i}年生" for i in (1, 2, 3)] + [f"高校{i}年生" for i in (1, 2, 3)]
    + [f"大学{i}年生" for i in (1, 2, 3, 4)] + [f"大学院{i}年生" for i in (1, 2)]
    + ["社会人", "その他"]
)
NO_UNKNOWN = "知らない熟語はなかった"
# 解答を送信の Q2：表示の難度にしては明らかに難しい熟語（知らない熟語と重なってもよい。集計で分ける）
NO_TOO_HARD = "明らかに難しい熟語はなかった"
FEELINGS = ["とてもやさしい", "やさしい", "ちょうどよい", "難しい", "とても難しい"]
# 解答を送信の Q4：問題の難度（やさしい・ふつう・難しい）に対して、難しさが合っていたか
COMPARED = ["やさしすぎた", "少しやさしかった", "合っていた", "少し難しかった", "難しすぎた"]
SCALE = ["1", "2", "3", "4", "5"]
REUSE = ["ぜひ使いたい", "時間があれば使いたい", "あまり使いたくない", "使いたくない"]
STRENGTHS = ["得意", "ふつう", "苦手"]
# アンケートの良かった点・悪かった点（いくつでも選べる。「特になし」はほかと同時に選べない。「その他」を選ぶと書く欄が出る）
NOTHING = "特になし"
OTHER = "その他"
GOOD_POINTS = [
    "知らない熟語を知るきっかけになった",
    "問題の難しさがちょうどよかった",
    "教科や難しさを自分で選べるのがよかった",
    "解けたときに達成感があった",
    "操作が分かりやすかった",
    "短い時間で遊べた",
    "見た目が分かりやすかった",
    NOTHING,
    OTHER,
]
BAD_POINTS = [
    "問題が難しすぎた",
    "問題がやさしすぎた",
    "知らない熟語が多かった",
    "教科とあまり関係のない熟語があった",
    "漢字の入力がしにくかった",
    "操作の仕方が分かりにくかった",
    "1問にかかる時間が長かった",
    "答えが何通りもありそうな問題があった",
    NOTHING,
    OTHER,
]

CONSENT_TITLE = "回答の利用について"
CONSENT_TEXT = (
    "この回答は、卒業研究（漢字抜け熟語パズル）の評価のために使います。"
    "名前と学年は回答の整理のためだけに使い、論文や発表では個人がわかる形で公表しません。"
)
# 問い合わせ先：ページのいちばん下に小さく出す。空のままなら出さない
CONTACT = "g2342067@tcu.ac.jp"


def now_text():
    return f"{datetime.now(JST):%Y-%m-%d %H:%M:%S}"


def question(number, text, note=None):
    """設問文を出す：「Q番号. 設問文」を太字で出し、補足（note）があれば次の行に小さく出す（前の設問との間は main/style.py の .eval-q であける）

    設問文をここで出すので、このあとに置く入力の部品は label_visibility="collapsed" にしてラベルを隠す。
    """
    st.markdown(f'<div class="eval-q">Q{number}. {text}</div>', unsafe_allow_html=True)
    if note:
        st.caption(note)


def ask_person():
    """名前・学年を聞き、(名前, 学年) を返す。一度送ると、続けて使っている間は入力済みになる

    名前は、解答の記録とアンケートを結びつけるのに使うので、全角・半角をそろえ（NFKC）、空白をすべて取り除いたものを返す。
    """
    name = st.text_input("**名前**", value=st.session_state.get("evaluation_name", ""))
    saved = st.session_state.get("evaluation_grade")
    # 学年は選ぶだけにする（filter_mode=None で文字の入力を止める。スマホでキーボードが出ないように）
    grade = st.selectbox("**学年**", GRADES, index=GRADES.index(saved) if saved in GRADES else None,
                         placeholder="選んでください", filter_mode=None)
    return "".join(unicodedata.normalize("NFKC", name).split()), grade


def ask_consent():
    """同意の文とチェックを枠で囲んで出し、チェックされているかを返す"""
    with st.container(border=True):
        st.markdown(f"**{CONSENT_TITLE}**")
        st.write(CONSENT_TEXT)
        return st.checkbox("上の内容に同意します", value=st.session_state.get("evaluation_consent", False))


def show_contact():
    if CONTACT:
        st.caption(f"問い合わせ先：{CONTACT}")


def send(sheet_name, header, row, name, grade, message=st):
    """1行送る。送れたら名前・学年・同意を入力済みとして残し、True を返す

    送っている間の表示と、送れなかったときの警告は message（ボタンの上に取った st.empty() の場所）に出す。
    """
    try:
        with message.container():
            with st.spinner("送信しています…"):
                append_row(sheet_name, header, row)
    except Exception:
        message.error("送信できませんでした。通信の状態を確かめて、もう一度「送信する」を押してください")
        return False
    st.session_state.evaluation_name = name
    st.session_state.evaluation_grade = grade
    st.session_state.evaluation_consent = True
    return True


def back_button(label, page):
    if st.button(label):
        st.session_state.page = page
        st.rerun()


def result_key(result):
    """同じ解答を2回送らないための目印（どの問題を、何秒で、どう解答したか）"""
    return f"{result['question_id']}|{result['seconds']}|{result['answers_text']}"


def fix_unknown(key, none_label=NO_UNKNOWN):
    """いくつでも選べる設問の選択を整える：「なし」の選択肢（none_label）とほかの選択肢は同時に選べないようにする

    「なし」を選んだらほかの選択を外し、ほかを選んだら「なし」を外す。
    知らなかった熟語（「知らない熟語はなかった」）、難度より難しい熟語（「明らかに難しい熟語はなかった」）と、アンケートの良かった点・悪かった点（「特になし」）で使う。
    """
    current = st.session_state.get(key) or []
    previous = st.session_state.get(key + "_previous", [])
    if none_label in current and none_label not in previous:
        current = [none_label]
    elif none_label in current and len(current) > 1:
        current = [word for word in current if word != none_label]
    st.session_state[key] = current
    st.session_state[key + "_previous"] = current


def ask_points(number, text, label, options, key):
    """良かった点・悪かった点の設問を出し、(選んだ選択肢のリスト, その他に書いた内容) を返す"""
    question(number, text, f"いくつでも選べます。なければ「{NOTHING}」を選んでください")
    chosen = st.pills(label, options, label_visibility="collapsed", selection_mode="multi",
                      key=key, on_change=fix_unknown, args=(key, NOTHING)) or []
    other = ""
    if OTHER in chosen:
        other = st.text_input(f"{label}（その他）", placeholder="その他の内容を書いてください",
                              label_visibility="collapsed", key=key + "_other")
    return chosen, other.strip()


def show():
    """解答の送信ページ：解答画面の「解答を送信」から開く。今回解いた問題の記録を1行送る

    評価実験の流れの途中では、名前・学年・同意は開始の画面で入力済みなので聞かず、送信後は「次へ」で次の問題へ進む。
    """
    page_header.show()
    result = st.session_state.get("result")
    if result is None:
        st.write("解答の記録が見つかりません")
        back_button("問題選択に戻る", "question_select")
        return

    in_flow = flow.in_flow()
    st.subheader("解答を送信")
    st.caption(flow.progress_text() + "　" + question_info() if in_flow else question_info())

    if st.session_state.get("evaluation_sent") == result_key(result):
        message = "送信しました  \nご協力ありがとうございます"
        # 流れの最後の問題（自由な1問）のあとは、ここで終わりと思われないよう、アンケートが残っていることを伝える
        step = flow.current_step() if in_flow else None
        if step is not None and step["stage"] == flow.STAGE_FREE:
            message += "  \n次のアンケートに答えたら評価実験は終了です"
        st.success(message)
        if in_flow:
            if st.button("次へ", type="primary"):
                flow.advance()
        else:
            back_button("問題選択に戻る", "question_select")
        return

    if in_flow:
        name, grade = st.session_state.evaluation_name, st.session_state.evaluation_grade
    else:
        name, grade = ask_person()
    unknown_key = f"unknown_{result['question_id']}_{result['seconds']}"
    question(1, "知らなかった熟語を選んでください", "いくつでも選べます。なければ「知らない熟語はなかった」を選んでください")
    unknown = st.pills(
        "知らなかった熟語", result["words"] + [NO_UNKNOWN], label_visibility="collapsed",
        selection_mode="multi", key=unknown_key, on_change=fix_unknown, args=(unknown_key,),
    )
    # Q2：表示の難度にしては明らかに難しい熟語。パズルの形の難しさと切り分けて、語の難度の当たり外れを語ごとに見るため
    level = difficulties_of(result["field"]).get(result["difficulty"], "")
    too_hard_key = f"too_hard_{result['question_id']}_{result['seconds']}"
    question(2, f"「{level}」の問題にしては、明らかに難しいと思った熟語を選んでください",
             f"いくつでも選べます。なければ「{NO_TOO_HARD}」を選んでください")
    too_hard = st.pills(
        "難度より難しい熟語", result["words"] + [NO_TOO_HARD], label_visibility="collapsed",
        selection_mode="multi", key=too_hard_key, on_change=fix_unknown, args=(too_hard_key, NO_TOO_HARD),
    )
    question(3, "この問題は自分にとって難しかったですか")
    feeling = st.radio("問題の難しさ", FEELINGS, index=None, horizontal=True, label_visibility="collapsed")
    # Q4 は Q3 のあとに聞く（先に難度との比較を聞くと、Q3 の答えが引っぱられるため）
    question(4, f"この問題の難しさは、「{level}」として合っていましたか")
    compared = st.radio("表示の難度との比較", COMPARED, index=None, horizontal=True, label_visibility="collapsed")
    consent = True if in_flow else ask_consent()

    # 警告と送信中の表示はボタンのすぐ上に出す（ボタンの下だと、スマホでは画面の外に出て気づきにくいため）
    message = st.empty()
    if st.button("送信する", type="primary"):
        if not name or grade is None:
            message.error("名前と学年を入力してください")
        elif not unknown:
            message.error("知らなかった熟語を選んでください。なければ「知らない熟語はなかった」を選んでください")
        elif not too_hard:
            message.error(f"明らかに難しいと思った熟語を選んでください。なければ「{NO_TOO_HARD}」を選んでください")
        elif feeling is None:
            message.error("問題の難しさを選んでください")
        elif compared is None:
            message.error(f"「{level}」として合っていたかを選んでください")
        elif not consent:
            message.error("同意のチェックを入れてください")
        else:
            unknown_words = [word for word in result["words"] if word in unknown]   # 問題の並び順にそろえる
            too_hard_words = [word for word in result["words"] if word in too_hard]
            row = [
                now_text(), name, grade,
                result["field"], result["difficulty"], result["word_count"], result["question"], result["question_id"],
                result["blank_count"], result["ok_count"], "別解" if result["alt"] else "",
                result["seconds"], result["answers_text"],
                len(unknown_words), " ".join(unknown_words),
                len(too_hard_words), " ".join(too_hard_words), feeling, compared,
            ] + flow.record_info()
            if send(ANSWER_SHEET, ANSWER_HEADER, row, name, grade, message):
                st.session_state.evaluation_sent = result_key(result)
                st.rerun()

    back_button("解答に戻る", "answer")
    show_contact()


def show_survey():
    """アンケートのページ：評価実験の流れの最後に開く。全体の感想を1行送る

    流れの中では、名前・学年・同意は開始の画面で入力済みなので聞かない。送ったら終わりの画面へ進む。
    """
    in_flow = flow.in_flow()
    page_header.show()
    st.subheader("評価実験アンケート")

    if st.session_state.get("survey_sent"):
        st.success("送信しました  \nご協力ありがとうございます")
        if in_flow:
            if st.button("次へ", type="primary"):
                flow.flow()["done"] = True
                st.session_state.page = "flow_end"
                st.rerun()
        else:
            back_button("タイトルに戻る", "title")
        return

    if in_flow:
        st.write("最後に、全体についてのアンケートに答えてください")
        name, grade = st.session_state.evaluation_name, st.session_state.evaluation_grade
    else:
        name, grade = ask_person()
    hidden = {"index": None, "label_visibility": "collapsed"}
    question(1, "面白かったですか", "1:まったく面白くなかった 〜 5:とても面白かった")
    fun = st.radio("面白さ", SCALE, horizontal=True, **hidden)
    question(2, "アプリ部分は使いやすかったですか", "1:とても使いにくかった 〜 5:とても使いやすかった")
    usability = st.radio("使いやすさ", SCALE, horizontal=True, **hidden)
    good, good_other = ask_points(3, "良かった点を選んでください", "良かった点", GOOD_POINTS, "survey_good")
    bad, bad_other = ask_points(4, "悪かった点を選んでください", "悪かった点", BAD_POINTS, "survey_bad")
    question(5, "今後も利用したいですか")
    reuse = st.radio("今後の利用", REUSE, **hidden)
    question(6, "改善案や要望、感想などを書いてください")
    comment = st.text_area("改善案や要望、感想", label_visibility="collapsed")
    consent = True if in_flow else ask_consent()

    # 警告と送信中の表示はボタンのすぐ上に出す（ボタンの下だと、スマホでは画面の外に出て気づきにくいため）
    message = st.empty()
    if st.button("送信する", type="primary"):
        if not name or grade is None:
            message.error("名前と学年を入力してください")
        elif None in (fun, usability, reuse) or not good or not bad or not comment.strip():
            message.error("すべての質問に答えてください")
        elif (OTHER in good and not good_other) or (OTHER in bad and not bad_other):
            message.error("「その他」を選んだ質問は、内容を書いてください")
        elif not consent:
            message.error("同意のチェックを入れてください")
        else:
            # 選んだ選択肢は、選択肢の並び順で「、」区切りにする
            row = [
                now_text(), name, grade, int(fun), int(usability),
                "、".join(p for p in GOOD_POINTS if p in good), good_other,
                "、".join(p for p in BAD_POINTS if p in bad), bad_other,
                reuse, comment.strip(),
            ]
            if send(SURVEY_SHEET, SURVEY_HEADER, row, name, grade, message):
                st.session_state.survey_sent = True
                st.rerun()

    if not in_flow:
        back_button("タイトルに戻る", "title")
    show_contact()
