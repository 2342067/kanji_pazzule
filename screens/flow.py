"""
評価実験の流れ（評価実験専用のURL ?mode=evaluation で開いたときだけ使う）

流れ:
    1. 開始の画面：説明、名前、学年、理科・社会の得意度、参加する教科（理科／社会／両方）、同意
       名前と学年で「開始」シートの記録を探し、あれば続きから始めるか、最初から始めるかを選ぶ
       新しい参加者は「開始」シートに1行書く
    2. 共通の問題（4問、すべて中）：教養のやさしい・難しい、選んだ教科のやさしい・難しい
       （両方を選んだ人は、選んだ教科を理科として進める）
       各条件の候補（CANDIDATES）から1つ選ぶ→問題画面→解答画面→送信→次へ
       1問目の問題画面だけ、最初から遊び方を開いておく（「問題をはじめる」で閉じる）
       解答する前に問題画面の「戻る」を押すと、候補を選ぶ画面に戻り、選び直したことを「選び直し」シートに書く
    3. 追加の問題（2問、中）：もう1つの教科のやさしい・難しい
       両方を選んだ人はそのまま進む。理科か社会を選んだ人には続けて解くかを聞く
    4. 自由な1問：いつもの問題選択画面で、教科・難度・大きさを自由に選ぶ
    5. 全体のアンケート（evaluation.show_survey）
    6. 終わりの画面：「続けて問題を解く」で普通の問題選択へ（ここからは流れの外）

流れの状態は st.session_state.flow に持つ。再読み込みで消えるので、続きはシートの記録から作り直す。
"""

import streamlit as st
from db.db import get_questions
from db.sheet import append_row, is_enabled, read_rows
from screens.title import WORD_COUNTS, difficulties_of

# ==== 共通の問題・追加の問題の候補 ====
# 条件（教科, 難度, 語数）ごとに、候補にする設問番号を書く（仮に設問1〜3）
FLOW_WORD_COUNT = 15
CANDIDATES = {
    ("教養", 1, FLOW_WORD_COUNT): [1, 2, 3],
    ("教養", 3, FLOW_WORD_COUNT): [1, 2, 3],
    ("理科", 1, FLOW_WORD_COUNT): [1, 2, 3],
    ("理科", 3, FLOW_WORD_COUNT): [1, 2, 3],
    ("社会", 1, FLOW_WORD_COUNT): [1, 2, 3],
    ("社会", 3, FLOW_WORD_COUNT): [1, 2, 3],
}
SUBJECTS = ["理科", "社会"]
EASY, HARD = 1, 3

# ==== 段階の名前（解答シートの「段階」の列に書く） ====
STAGE_COMMON = "共通"
STAGE_EXTRA = "追加"
STAGE_FREE = "自由な1問"
STAGE_OUTSIDE = "流れの外"
FLOW_STAGES = (STAGE_COMMON, STAGE_EXTRA, STAGE_FREE)

# ==== 参加する教科の選択肢 ====
# 両方を選んだ人は、理科を共通の問題、社会を追加の問題として進める
CHOICE_BOTH = "両方"
CHOICES = {
    "理科": "理科（教養2問、理科2問、自由に選ぶ1問、の計5問）",
    "社会": "社会（教養2問、社会2問、自由に選ぶ1問、の計5問）",
    CHOICE_BOTH: "両方（教養2問、理科2問、社会2問、自由に選ぶ1問、の計7問）",
}

# ==== 開始シート ====
START_SHEET = "開始"
START_HEADER = ["開始日時", "名前", "学年", "理科", "社会", "選んだ教科"]

# ==== 選び直しシート ====
# 共通・追加の問題で、解答する前に「戻る」で候補を選ぶ画面に戻ったときに1行書く（参加者には知らせない）
REPICK_SHEET = "選び直し"
REPICK_HEADER = [
    "送信日時", "名前", "学年", "教科", "難度", "語数", "設問番号", "問題ID",
    "やめるまでの秒数", "その時点の解答", "段階", "何問目", "最初に選んだ教科",
]

INTRO_TEXT = (
    "漢字抜け熟語パズルの評価実験にご協力いただき、ありがとうございます。  \n"
    "この評価実験では、決められた問題をいくつか解いたあと、好きな問題を1問解き、最後にアンケートに答えていただきます。"
    "問題を1問解くごとに、知らなかった熟語と、感じた難しさを選択してください。  \n"
    "途中でページを閉じてしまっても、同じ名前と学年を入れれば続きから始められます。"
)


def is_evaluation_url():
    """評価実験専用のURL（?mode=evaluation）で開いているかを返す"""
    return st.query_params.get("mode") == "evaluation"


def flow():
    """流れの状態を返す。流れを始めていなければ None"""
    return st.session_state.get("flow")


def in_flow():
    """流れの途中（終わりの画面の前）かどうかを返す"""
    f = flow()
    return f is not None and not f.get("done")


def subject_of(choice):
    """参加する教科の選択から、共通の問題で解く教科を返す（両方なら理科）"""
    return "社会" if choice == "社会" else "理科"


def build_steps(subject, with_extra):
    """流れの問題の並びを作る。各要素は {"stage", "field", "difficulty"}（自由な1問は教科と難度が None）"""
    other = SUBJECTS[1 - SUBJECTS.index(subject)]
    steps = [
        {"stage": STAGE_COMMON, "field": "教養", "difficulty": EASY},
        {"stage": STAGE_COMMON, "field": "教養", "difficulty": HARD},
        {"stage": STAGE_COMMON, "field": subject, "difficulty": EASY},
        {"stage": STAGE_COMMON, "field": subject, "difficulty": HARD},
    ]
    if with_extra:
        steps += [
            {"stage": STAGE_EXTRA, "field": other, "difficulty": EASY},
            {"stage": STAGE_EXTRA, "field": other, "difficulty": HARD},
        ]
    steps.append({"stage": STAGE_FREE, "field": None, "difficulty": None})
    return steps


def current_step():
    """今の問題（流れの途中でなければ None）"""
    f = flow()
    if not in_flow() or f["index"] >= len(f["steps"]):
        return None
    return f["steps"][f["index"]]


def record_info():
    """解答シート・選び直しシートに書く、流れの情報 [段階, 何問目, 最初に選んだ教科] を返す"""
    f = flow()
    step = current_step()
    if f is None:
        return [STAGE_OUTSIDE, "", ""]
    if step is None:
        return [STAGE_OUTSIDE, "", f["choice"]]
    return [step["stage"], f["index"] + 1, f["choice"]]


def common_count():
    return sum(1 for step in build_steps("理科", False) if step["stage"] == STAGE_COMMON)


def should_ask_extra():
    """共通の問題が終わったところで、追加の問題を解くか聞くかどうか（理科か社会を選んだ人に1回だけ聞く）"""
    f = flow()
    return f["choice"] != CHOICE_BOTH and not f["extra_asked"] and f["index"] == common_count()


def go_to_step():
    """今の問題に合わせて画面を移る（共通・追加は候補を選ぶ画面、自由な1問は案内の画面、最後はアンケート）"""
    step = current_step()
    if step is None:
        st.session_state.page = "survey"
    elif step["stage"] == STAGE_FREE:
        st.session_state.page = "flow_free"
    else:
        st.session_state.field = step["field"]
        st.session_state.difficulty = step["difficulty"]
        st.session_state.word_count = FLOW_WORD_COUNT
        st.session_state.page = "flow_pick"
    st.rerun()


def advance():
    """送信が終わったあと、次の問題へ進む。共通の問題が終わったところで、理科か社会を選んだ人には追加を解くか聞く"""
    f = flow()
    f["index"] += 1
    if should_ask_extra():
        st.session_state.page = "flow_extra"
        st.rerun()
    go_to_step()


def progress_text():
    """「1問目／全5問」のような進み具合"""
    f = flow()
    return f"{f['index'] + 1}問目／全{len(f['steps'])}問"


def take_first_help():
    """流れの1問目の問題画面で、最初から遊び方を開くかどうかを返す（1回だけ True を返す）

    新しく始めた人の1問目だけ。続きから始めた人、選び直して別の問題に入ったときは開かない。
    """
    f = flow()
    step = current_step()
    if step is None or step["stage"] == STAGE_FREE or not f.get("help_pending"):
        return False
    f["help_pending"] = False
    return True


def is_repick_target():
    """問題画面の「戻る」で候補を選ぶ画面に戻る問題（流れの共通・追加の問題）かどうか"""
    step = current_step()
    return step is not None and step["stage"] != STAGE_FREE


def record_repick(question_id, seconds, answers_text):
    """選び直したことを「選び直し」シートに1行書く。送れなくても画面は止めない（参加者には知らせないため）"""
    from screens.evaluation import now_text
    f = flow()
    row = [
        now_text(), f["name"], f["grade"],
        st.session_state.get("field"), st.session_state.get("difficulty"), st.session_state.get("word_count"),
        st.session_state.get("question"), question_id, seconds, answers_text,
    ] + record_info()
    try:
        append_row(REPICK_SHEET, REPICK_HEADER, row)
    except Exception:
        pass


def same_person(row, name, grade):
    return len(row) >= 3 and row[1] == name and row[2] == grade


def find_previous(name, grade):
    """名前と学年が同じ人の前回の記録を探す。見つかれば流れの状態（dict）、なければ None"""
    starts = [row for row in read_rows(START_SHEET) if same_person(row, name, grade)]
    if not starts:
        return None
    start = starts[-1] + [""] * len(START_HEADER)
    _date, _name, _grade, science, social, choice = start[:len(START_HEADER)]
    if choice not in CHOICES:
        return None

    from screens.evaluation import ANSWER_SHEET, ANSWER_HEADER, SURVEY_SHEET
    stage_col = ANSWER_HEADER.index("段階")
    number_col = ANSWER_HEADER.index("何問目")
    answered = []
    for row in read_rows(ANSWER_SHEET):
        row = row + [""] * len(ANSWER_HEADER)
        if same_person(row, name, grade) and row[stage_col] in FLOW_STAGES and row[number_col].isdigit():
            answered.append((row[stage_col], int(row[number_col])))
    survey_done = any(same_person(row, name, grade) for row in read_rows(SURVEY_SHEET))

    with_extra = choice == CHOICE_BOTH or any(stage == STAGE_EXTRA for stage, _n in answered)
    done_count = max((n for _stage, n in answered), default=0)
    return {
        "name": name, "grade": grade, "science": science, "social": social,
        "choice": choice, "subject": subject_of(choice),
        "steps": build_steps(subject_of(choice), with_extra), "index": done_count,
        "extra_asked": with_extra or done_count > common_count(),
        "help_pending": False, "survey_done": survey_done, "done": False,
    }


def start_new(name, grade, science, social, choice):
    """新しい参加者として「開始」シートに1行書き、流れの状態を返す"""
    from screens.evaluation import now_text
    append_row(START_SHEET, START_HEADER, [now_text(), name, grade, science, social, choice])
    with_extra = choice == CHOICE_BOTH
    return {
        "name": name, "grade": grade, "science": science, "social": social,
        "choice": choice, "subject": subject_of(choice),
        "steps": build_steps(subject_of(choice), with_extra), "index": 0, "extra_asked": with_extra,
        "help_pending": True, "survey_done": False, "done": False,
    }


def begin(state):
    """流れを始める（または続きから始める）。名前などは送信のときに入力済みとして使う"""
    st.session_state.flow = state
    st.session_state.evaluation_name = state["name"]
    st.session_state.evaluation_grade = state["grade"]
    st.session_state.evaluation_consent = True
    st.session_state.pop("flow_resume", None)
    f = flow()
    if f["index"] >= len(f["steps"]):
        st.session_state.page = "flow_end" if f["survey_done"] else "survey"
        st.rerun()
    if should_ask_extra():
        st.session_state.page = "flow_extra"
        st.rerun()
    go_to_step()


# ==== 画面 ====

def show_start():
    """開始の画面"""
    from screens.evaluation import (
        STRENGTHS, ask_consent, ask_person, question, show_contact,
    )

    st.subheader("評価実験")
    if not is_enabled():
        st.error("評価実験の回答を送る設定がありません")
        return
    st.write(INTRO_TEXT)

    resume = st.session_state.get("flow_resume")
    if resume:
        st.info(f"前回は{resume['index']}問目まで送信済みです  \n続きから始めますか")
        if st.button("続きから始める", type="primary"):
            begin(resume)
        if st.button("最初から始める"):
            try:
                state = start_new(resume["name"], resume["grade"], st.session_state.flow_input["science"],
                                  st.session_state.flow_input["social"], st.session_state.flow_input["choice"])
            except Exception:
                st.error("送信できませんでした。通信の状態を確かめて、もう一度押してください")
                return
            begin(state)
        return

    name, grade = ask_person()
    hidden = {"index": None, "label_visibility": "collapsed"}
    question(1, "理科は得意ですか")
    science = st.radio("理科", STRENGTHS, horizontal=True, **hidden)
    question(2, "社会は得意ですか")
    social = st.radio("社会", STRENGTHS, horizontal=True, **hidden)
    question(3, "どちらで参加しますか", "理科か社会を選んだ場合も、途中でもう1つの教科の2問を追加できます")
    choice = st.radio("参加する教科", list(CHOICES), format_func=CHOICES.get, **hidden)
    consent = ask_consent()

    if st.button("始める", type="primary"):
        if not name or grade is None:
            st.error("名前と学年を入力してください")
        elif None in (science, social, choice):
            st.error("すべての質問に答えてください")
        elif not consent:
            st.error("同意のチェックを入れてください")
        else:
            try:
                previous = find_previous(name, grade)
                if previous is not None:
                    st.session_state.flow_resume = previous
                    st.session_state.flow_input = {"science": science, "social": social, "choice": choice}
                    st.rerun()
                state = start_new(name, grade, science, social, choice)
            except Exception:
                st.error("送信できませんでした。通信の状態を確かめて、もう一度「始める」を押してください")
                return
            begin(state)
    show_contact()


def show_pick():
    """共通・追加の問題：その条件の候補から1つ選ぶ画面"""
    step = current_step()
    if step is None or step["stage"] == STAGE_FREE:
        go_to_step()
    st.subheader(progress_text())
    label = "・".join([step["field"], difficulties_of(step["field"])[step["difficulty"]], WORD_COUNTS[FLOW_WORD_COUNT]])
    st.write(f"**{label}**の問題です  \n下の3問から1つ選んで解いてください  \n"
             "解答する前なら、問題画面の「戻る」で別の問題に選び直せます")
    count = len(get_questions(step["field"], step["difficulty"], FLOW_WORD_COUNT))
    numbers = [n for n in CANDIDATES[(step["field"], step["difficulty"], FLOW_WORD_COUNT)] if n <= count]
    columns = st.columns(len(numbers))
    for column, number in zip(columns, numbers):
        if column.button(f"設問{number}", key=f"flow_pick_{number}", use_container_width=True):
            st.session_state.question = number
            st.session_state.page = "question"
            st.rerun()


def show_extra():
    """共通の問題のあと、理科か社会を選んだ人に、追加の問題を解くか聞く画面"""
    f = flow()
    other = SUBJECTS[1 - SUBJECTS.index(f["subject"])]
    st.subheader("共通の問題が終わりました")
    st.write(f"時間があれば、{other}の問題をあと2問解いていただけませんか  \n解かない場合は、好きな問題を1問解いて終わりです")
    if st.button(f"{other}の2問も解く", type="primary"):
        f["steps"] = build_steps(f["subject"], True)
        f["extra_asked"] = True
        go_to_step()
    if st.button("解かずに進む"):
        f["extra_asked"] = True
        go_to_step()


def show_free():
    """自由な1問の案内の画面"""
    st.subheader(progress_text())
    st.write("最後に、好きな問題を1問解いてください  \n教科、熟語難度、問題の大きさを自由に選べます")
    if st.button("問題を選ぶ", type="primary"):
        st.session_state.difficulty = None
        st.session_state.word_count = None
        st.session_state.page = "title"
        st.rerun()


def show_end():
    """終わりの画面"""
    st.subheader("評価実験は以上です")
    st.write("ご協力ありがとうございました  \n続けて問題を解いて、そのたびに解答を送っていただけると、さらに助かります")
    if st.button("続けて問題を解く", type="primary"):
        st.session_state.page = "title"
        st.rerun()
