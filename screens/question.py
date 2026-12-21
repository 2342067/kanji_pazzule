import streamlit as st
from db.db import get_questions, get_question_words
from screens import flow
from screens.puzzle_component import puzzle
from screens.title import WORD_COUNTS, difficulties_of
from screens.ui_common import APP_TITLE, about_data


def build_words(question_words, with_answers=False):
    """DBの (word, blank_position, blank_number) の行を、画面表示用の形に変換する

    同じ熟語に空欄が複数ある場合は、同じ熟語の行が複数あるものとしてまとめる。
    空欄の位置は {"n": 空欄番号}、それ以外の文字は {"c": 漢字} にする。
    with_answers が True のときは、空欄にも {"a": 正解の漢字} を付ける（解答画面用）。
    熟語は文字数の少ない順に並べる。
    """
    blanks = {}
    order = []
    for word, blank_position, blank_number in question_words:
        if word not in blanks:
            blanks[word] = {}
            order.append(word)
        blanks[word][blank_position] = blank_number

    words = []
    for word in order:
        chars = []
        for i, c in enumerate(word):
            if i in blanks[word]:
                ch = {"n": blanks[word][i]}
                if with_answers:
                    ch["a"] = c
                chars.append(ch)
            else:
                chars.append({"c": c})
        words.append(chars)

    return sorted(words, key=len)


def current_question_id():
    """選んでいる問題のidを返す。見つからなければ None"""
    questions = get_questions(
        st.session_state.get("field"),
        st.session_state.get("difficulty"),
        st.session_state.get("word_count"),
    )
    number = st.session_state.get("question")
    if not questions or number is None or number > len(questions):
        return None
    return questions[number - 1][0]


def question_info():
    """選んでいる問題を「教科・熟語難度・問題の大きさ・設問番号」の形で返す（例：教養・難しい・大・設問10）

    評価実験の流れの共通・追加の問題では、設問番号ではなく、候補を選ぶ画面で押した番号（1〜3）を出す
    （候補は設問1・3・4のように飛ぶことがあり、押した番号と食い違うと戸惑うため。記録する設問番号は実際の番号のまま）
    """
    number = st.session_state.get("question")
    if flow.is_repick_target() and st.session_state.get("flow_pick_position"):
        number = st.session_state.flow_pick_position
    return "・".join([
        str(st.session_state.get("field")),
        difficulties_of(st.session_state.get("field")).get(st.session_state.get("difficulty"), ""),
        WORD_COUNTS.get(st.session_state.get("word_count"), ""),
        "設問" + str(number),
    ])


def show():
    question_id = current_question_id()

    if question_id is None:
        st.write("問題が見つかりません")
        if st.button("戻る"):
            st.session_state.page = "question_select"
            st.rerun()
        return

    words = build_words(get_question_words(question_id))

    # 評価実験の流れの1問目だけ、最初から遊び方を開いておく
    data = {"title": APP_TITLE, "info": question_info(), "words": words, "firstHelp": flow.take_first_help(),
            "about": about_data()}
    result = puzzle(key=f"puzzle_{question_id}", data=data, on_submit_change=lambda: None, on_back_change=lambda: None)

    if result.submit is not None:
        st.session_state.answers = result.submit["answers"]
        st.session_state.seconds = result.submit.get("seconds", 0)
        st.session_state.page = "answer"
        st.rerun()

    # 戻る：評価実験の流れの共通・追加の問題では、候補を選ぶ画面に戻る（別の問題に選び直せる）
    # そのとき、やめるまでの秒数とその時点の解答を「選び直し」シートに書く（解答シートの「解答」列と同じ「1=学 2=」の形）
    if result.back:
        if flow.is_repick_target():
            answers = result.back.get("answers", {}) if isinstance(result.back, dict) else {}
            seconds = result.back.get("seconds", 0) if isinstance(result.back, dict) else 0
            numbers = sorted({ch["n"] for word in words for ch in word if "n" in ch})
            answers_text = " ".join(f"{n}={answers.get(str(n), '')}" for n in numbers)
            flow.record_repick(question_id, seconds, answers_text)
            st.session_state.page = "flow_pick"
        else:
            st.session_state.page = "question_select"
        st.rerun()
