"""
評価実験の流れ（評価実験専用のURL ?mode=evaluation で開いたときだけ使う）

流れ:
    1. 開始の画面（2枚）
       1枚目：説明、名前、学年、同意。名前と学年で「開始」シートの記録を探し、あれば続きから始めるか、最初から始めるかを選ぶ
       2枚目：理科・社会の得意度、参加する教科（理科／社会／両方）。「始める」で「開始」シートに1行書く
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
from screens import page_header
from screens.title import WORD_COUNTS, difficulties_of
from screens.ui_common import SUBJECT_WORDS_NOTE

# ==== 共通の問題・追加の問題の候補 ====
# 条件（教科, 難度, 語数）ごとに、候補にする設問番号を書く
FLOW_WORD_COUNT = 15
# 2026-12-26 選定：この6条件は23問ずつ登録し、設問21〜23を評価実験の候補にする
#   （設問21〜23は問題選択には出さない。question_select.PUBLIC_QUESTION_COUNT）。
#   5倍作った中から、公開用の20問を選んだ残りのうち、3文字以上の熟語・番号の数・見える文字の割合が
#   その条件の中央値に近い問題を並べ、その中から3問を手で選んだ（3問どうしの共通する熟語は、
#   社会やさしいの2語・教養やさしいの1語を除いて0）
CANDIDATES = {
    ("教養", 1, FLOW_WORD_COUNT): [21, 22, 23],
    ("教養", 3, FLOW_WORD_COUNT): [21, 22, 23],
    ("理科", 1, FLOW_WORD_COUNT): [21, 22, 23],
    ("理科", 3, FLOW_WORD_COUNT): [21, 22, 23],
    ("社会", 1, FLOW_WORD_COUNT): [21, 22, 23],
    ("社会", 3, FLOW_WORD_COUNT): [21, 22, 23],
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
    "理科": "理科（教養2・理科2・自由1の計5問）",
    "社会": "社会（教養2・社会2・自由1の計5問）",
    CHOICE_BOTH: "両方（教養2・理科2・社会2・自由1の計7問）",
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
    # 段落（空行）で分けて、間をあけて読みやすくする
    "漢字抜け熟語パズルの評価実験にご協力いただき、ありがとうございます。\n\n"
    "この評価実験では、決められた問題をいくつか解いたあと、好きな問題を1問解き、最後にまとめのアンケートに答えていただきます。  \n"
    "問題を1問解くごとに、知らなかった熟語や難しすぎると思った熟語、感じた難しさを選択してください。\n\n"
    "問題と問題の間で一度閉じても、同じ名前と学年を入れれば続きから始められます。"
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


def is_first_question():
    """評価実験の流れの1問目かどうか（解答画面で模範解答の切り替えを目立たせるため）"""
    if not in_flow():
        return False
    step = current_step()
    return step is not None and step["stage"] != STAGE_FREE and flow()["index"] == 0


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
    """開始の画面（2枚に分ける）

    1枚目：説明、名前、学年、同意、「次へ」。名前と学年で「開始」シートの記録を探す
        記録がある人には「続きから始める」「最初から始める」を聞く
    2枚目：記録がない人と「最初から始める」を押した人に、理科・社会の得意度と参加する教科を聞き、「始める」で流れを始める
        「戻る」で1枚目に戻り、名前と学年を直せる
    """
    from screens.evaluation import ask_consent, ask_person, show_contact

    page_header.show()
    st.subheader("評価実験")
    if not is_enabled():
        st.error("評価実験の回答を送る設定がありません")
        return
    st.write(INTRO_TEXT)

    resume = st.session_state.get("flow_resume")
    if resume:
        show_resume(resume)
    elif st.session_state.get("flow_start_page") == "questions":
        show_start_questions()
    else:
        name, grade = ask_person()
        consent = ask_consent()

        # 警告と読み込み中の表示はボタンのすぐ上に出す（ボタンの下だと、スマホでは画面の外に出て気づきにくいため）
        message = st.empty()
        if st.button("次へ", type="primary"):
            if not name or grade is None:
                message.error("名前と学年を入力してください")
            elif not consent:
                message.error("同意のチェックを入れてください")
            else:
                try:
                    with message.container():
                        with st.spinner("記録を確認しています…"):
                            previous = find_previous(name, grade)
                except Exception:
                    message.error("読み込めませんでした。通信の状態を確かめて、もう一度「次へ」を押してください")
                    return
                # 名前・学年・同意は入力済みとして残す（2枚目の「戻る」で戻ったときと、送信のときに使う）
                st.session_state.evaluation_name = name
                st.session_state.evaluation_grade = grade
                st.session_state.evaluation_consent = True
                if previous is not None:
                    st.session_state.flow_resume = previous
                else:
                    st.session_state.flow_start_page = "questions"
                st.rerun()
    show_contact()


def show_resume(resume):
    """開始の画面：前回の記録がある人に、続きから始めるか、最初から始めるかを聞く"""
    st.info(f"前回は{resume['index']}問目まで送信済みです  \n続きから始めますか")
    if st.button("続きから始める", type="primary"):
        begin(resume)
    if st.button("最初から始める"):
        st.session_state.pop("flow_resume", None)
        st.session_state.flow_start_page = "questions"
        st.rerun()


def show_start_questions():
    """開始の画面の2枚目：理科・社会の得意度と参加する教科を聞き、「始める」で流れを始める"""
    from screens.evaluation import STRENGTHS, question

    name, grade = st.session_state.evaluation_name, st.session_state.evaluation_grade
    hidden = {"index": None, "label_visibility": "collapsed"}
    question(1, "理科は得意ですか")
    science = st.radio("理科", STRENGTHS, horizontal=True, **hidden)
    question(2, "社会は得意ですか")
    social = st.radio("社会", STRENGTHS, horizontal=True, **hidden)
    question(3, "どちらで参加しますか",
             "自由1は、教科や難しさを自分で選ぶ1問です  \n理科か社会を選んだ場合も、途中でもう1つの教科の2問を追加できます")
    choice = st.radio("参加する教科", list(CHOICES), format_func=CHOICES.get, **hidden)

    # 警告と読み込み中の表示はボタンのすぐ上に出す
    message = st.empty()
    if st.button("始める", type="primary"):
        if None in (science, social, choice):
            message.error("すべての質問に答えてください")
        else:
            try:
                with message.container():
                    with st.spinner("送信しています…"):
                        state = start_new(name, grade, science, social, choice)
            except Exception:
                message.error("送信できませんでした。通信の状態を確かめて、もう一度「始める」を押してください")
                return
            st.session_state.pop("flow_start_page", None)
            begin(state)
    if st.button("戻る"):
        st.session_state.pop("flow_start_page", None)
        st.rerun()


def show_intro():
    """開始の画面の説明を読み直す画面（1問目の候補を選ぶ画面の「説明に戻る」から開く）
    開始の画面そのものには戻さない（開始シートに記録済みで、もう一度「次へ」を押すと続きからの確認になるため）"""
    page_header.show()
    st.subheader("評価実験")
    st.write(INTRO_TEXT)
    if st.button("問題の選択に戻る", type="primary"):
        st.session_state.page = "flow_pick"
        st.rerun()


def is_free_step():
    """評価実験の流れの、自由な1問のところかどうか（タイトル画面に「案内に戻る」を出すため）"""
    if not in_flow():
        return False
    step = current_step()
    return step is not None and step["stage"] == STAGE_FREE


def show_pick():
    """共通・追加の問題：その条件の候補から1つ選ぶ画面"""
    step = current_step()
    if step is None or step["stage"] == STAGE_FREE:
        go_to_step()
    page_header.show()
    st.subheader(progress_text())
    # 問題の大きさは、大きさだと分かるよう語数を添える（例：教養・やさしい・中（15語））
    size = f"{WORD_COUNTS[FLOW_WORD_COUNT]}（{FLOW_WORD_COUNT}語）"
    label = "・".join([step["field"], difficulties_of(step["field"])[step["difficulty"]], size])
    count = len(get_questions(step["field"], step["difficulty"], FLOW_WORD_COUNT))
    numbers = [n for n in CANDIDATES[(step["field"], step["difficulty"], FLOW_WORD_COUNT)] if n <= count]
    # 太字は <b> で付ける（Markdown の ** は「）」の直後で閉じられず、記号がそのまま出てしまうため）
    text = (f"<b>{label}</b>の問題です<br>下の{len(numbers)}つから好きな番号を1つ選んで解いてください<br>"
            "解答する前なら、問題画面の「戻る」で別の問題に選び直せます")
    # 理科・社会の問題の前には、熟語の性質（教科らしくない語も含む）を伝える
    if step["field"] in SUBJECTS:
        # 読み飛ばされないよう、色を付けて太字にする
        text += f'<br><span style="color:#b45309;font-weight:bold">{SUBJECT_WORDS_NOTE}</span>'
    st.markdown(text, unsafe_allow_html=True)
    # ボタンは設問番号ではなく 1、2、3 と出す（順番に解くものではなく、どれを選んでもよいと分かるように）
    # 横1列に並べる（st.columns はスマホの幅で縦に並んでしまうため、横向きの入れ物を使う。見た目は main/style.py）
    with st.container(horizontal=True, key="flow_pick_numbers"):
        for position, number in enumerate(numbers, 1):
            if st.button(str(position), key=f"flow_pick_{number}"):
                st.session_state.question = number
                # 問題画面と解答画面の「設問○」には、この押した番号を出す（question.question_info）
                st.session_state.flow_pick_position = position
                st.session_state.page = "question"
                st.rerun()

    # 説明を読み落としたとき用の戻るボタン（問題を解く前の画面にだけ付ける）
    #   1問目：開始の画面の説明を読み直す画面へ
    #   追加の1問目（解くか聞かれた人）：解くか聞く画面へ（「解かずに進む」を選び直せる）
    f = flow()
    if step["stage"] == STAGE_COMMON and f["index"] == 0:
        if st.button("説明に戻る"):
            st.session_state.page = "flow_intro"
            st.rerun()
    elif step["stage"] == STAGE_EXTRA and f["index"] == common_count() and f["choice"] != CHOICE_BOTH:
        if st.button("戻る"):
            st.session_state.page = "flow_extra"
            st.rerun()


def show_extra():
    """共通の問題のあと、理科か社会を選んだ人に、追加の問題を解くか聞く画面"""
    f = flow()
    other = SUBJECTS[1 - SUBJECTS.index(f["subject"])]
    page_header.show()
    st.subheader("共通の問題が終わりました")
    st.write(f"時間があれば、{other}の問題をあと2問解いていただけませんか  \n解かない場合は、好きな問題を1問解いて終わりです")
    if st.button(f"{other}の2問も解く", type="primary"):
        f["steps"] = build_steps(f["subject"], True)
        f["extra_asked"] = True
        go_to_step()
    if st.button("解かずに進む"):
        # 追加の候補を選ぶ画面から「戻る」で来て選び直した場合に備え、追加の問題を外しておく
        f["steps"] = build_steps(f["subject"], False)
        f["extra_asked"] = True
        go_to_step()


def show_free():
    """自由な1問の案内の画面"""
    page_header.show()
    st.subheader(progress_text())
    st.write("最後に、全ての問題の中から好きな問題を1問解いてください  \n教科、難度、問題の大きさを自由に選べます\n\n"
             "ここからは実際のアプリと同じ見た目です。  \n最後のアンケートの使いやすさは、以降の画面での操作感で答えてください")
    if st.button("問題を選ぶ", type="primary"):
        # 教科も選び直してもらうので、それまでの問題の教科をタイトル画面で「前回の教科」として示さない
        st.session_state.field = None
        st.session_state.difficulty = None
        st.session_state.word_count = None
        st.session_state.page = "title"
        st.rerun()


def show_end():
    """終わりの画面"""
    page_header.show()
    # 終わったことが一目で分かるよう、緑の枠の中に大きく出す（色は解答画面の正解の緑と同じ）
    # 狭い画面でも「ご協力ありがとうございました」が1行に収まるよう、文字の大きさを画面の幅に合わせる
    st.markdown(
        '<div style="border:2px solid #16a34a;background:#f0fdf4;border-radius:12px;padding:20px 16px;'
        'text-align:center;margin:8px 0 24px">'
        '<div style="color:#16a34a;font-size:clamp(22px,7.5vw,28px);font-weight:bold;line-height:1.4">評価実験は以上です</div>'
        '<div style="color:#166534;font-size:clamp(16px,5vw,20px);font-weight:bold;line-height:1.5;margin-top:6px;white-space:nowrap">'
        'ご協力ありがとうございました</div></div>',
        unsafe_allow_html=True,
    )
    st.write("同じリンクから自分の名前で入り、「続きから始める」を選ぶと他の問題を解くこともできます。\n\n"
             "続けて問題を解いたら、そのたびに解答を送っていただけると、さらに助かります")
    if st.button("続けて問題を解く", type="primary"):
        st.session_state.page = "title"
        st.rerun()
