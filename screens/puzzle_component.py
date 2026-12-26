import streamlit as st
from screens.ui_common import COMMON_CSS, COMMON_JS

HTML = '<div class="root"></div>'

CSS = COMMON_CSS + """
.box input {
    width: 100%; border: none; background: transparent; outline: none;
    font-size: 24px; text-align: center; padding: 0; font-family: inherit; color: var(--fg);
}
.box.selected { background: var(--sel-bg); border-color: var(--sel-border); }
.box.error { border-color: var(--err); background: var(--err-bg); }
.box.error input { color: var(--err); font-size: 16px; }
.blank.selected { background: var(--sel-bg); border-color: var(--sel-border); }
.blank { user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; touch-action: manipulation; }
"""

JS = COMMON_JS + """
export default function(component) {
    const { parentElement, data, setTriggerValue } = component;
    const root = parentElement.querySelector(".root");

    // 再実行されても入力を失わないよう、状態は parentElement に持たせる
    if (!parentElement.puzzleState) {
        // pausedMs は遊び方を開いていた時間の合計、pauseStart は遊び方を開いた時刻（開いていなければ null）
        parentElement.puzzleState = { answers: {}, drafts: {}, selected: null, warning: "", confirm: false, backConfirm: false, startedAt: Date.now(), pausedMs: 0, pauseStart: null };
        // 評価実験の流れの1問目（data.firstHelp）は、最初から遊び方を開いておく（開いている間は経過時間を止める）
        if (data.firstHelp) {
            parentElement.puzzleState.firstHelp = true;
            parentElement.puzzleState.pauseStart = parentElement.puzzleState.startedAt;
        }
    }
    const state = parentElement.puzzleState;

    const words = data.words;
    const numbers = [];
    words.forEach((w) => w.forEach((ch) => {
        if (ch.n !== undefined && !numbers.includes(ch.n)) numbers.push(ch.n);
    }));
    numbers.sort((a, b) => a - b);

    root.innerHTML = "";
    // ヘッダー：右に「戻る」と「遊び方」。「遊び方」は今の画面に重ねて出し、開いている間は経過時間を止める
    // 評価実験の回答を送れる設定のときは、その右に「評価実験について」（スマホの幅ではアイコンだけ）。開いている間は同じく経過時間を止める
    const headerButtons = [[ICON_BACK, "戻る", null], [ICON_HELP, "遊び方", null]];
    if (data.about) headerButtons.push(aboutButton(root, data.about, true, () => pauseTimer()));
    const header = makeHeader(data.title || "", headerButtons, false);
    const backButton = header.buttons[0];
    const helpButton = header.buttons[1];
    const bar = el("div", "bar");
    const warning = el("div", "warning");
    // 経過時間：この問題を開いてからの時間を1秒ごとに表示する。遊び方を開いていた時間は除く
    const elapsed = () => {
        const paused = state.pausedMs + (state.pauseStart === null ? 0 : Date.now() - state.pauseStart);
        return Math.floor((Date.now() - state.startedAt - paused) / 1000);
    };
    const infoRow = makeQuestionInfo(data.info, elapsed());
    header.appendChild(infoRow);
    clearInterval(parentElement.puzzleTimer);
    parentElement.puzzleTimer = setInterval(() => { infoRow.time.textContent = formatTime(elapsed()); }, 1000);
    header.appendChild(bar);
    header.appendChild(warning);
    root.appendChild(header);
    const grid = el("div", "grid");
    grid.style.gridTemplateRows = "repeat(" + Math.ceil(words.length / 3) + ", auto)";
    root.appendChild(grid);
    const submitButton = el("button", "submit", "解答する");
    submitButton.type = "button";
    root.appendChild(submitButton);

    // 上の解答欄：四角そのものが入力欄
    numbers.forEach((n) => {
        const box = document.createElement("div");
        box.className = "box";
        box.dataset.num = n;
        box.innerHTML = '<span class="n"></span><input autocomplete="off" autocorrect="off" autocapitalize="off" spellcheck="false" enterkeyhint="done">';
        box.querySelector(".n").textContent = n;
        const input = box.querySelector("input");
        input.addEventListener("focus", () => select(n));
        // 四角をタップすると、選択中かどうかに関係なく、その番号の入力に移る（入力欄に直接フォーカスする）
        input.addEventListener("blur", () => check(n, input.value));
        input.addEventListener("keydown", (e) => {
            if (e.key === "Enter" && !e.isComposing) input.blur();
        });
        bar.appendChild(box);
    });

    // 問題（熟語）：空欄の番号は四角の下に出す
    words.forEach((w) => {
        const word = el("div", "word");
        w.forEach((ch) => {
            const slot = el("div", "slot");
            const num = el("span", "n");
            if (ch.n !== undefined) {
                const blank = el("span", "blank");
                blank.dataset.num = ch.n;
                blank.addEventListener("click", () => tapBlank(ch.n));
                slot.appendChild(blank);
                num.textContent = ch.n;
            } else {
                slot.appendChild(el("span", "ch", ch.c));
            }
            slot.appendChild(num);
            word.appendChild(slot);
        });
        grid.appendChild(word);
    });

    // 問題側の空欄のタップ
    //   選んでいない番号の空欄：その番号を選ぶ（同じ番号をハイライトするだけで、キーボードは出さない）
    //   選んでいる番号の空欄（2回目のタップ）：上の解答欄の同じ番号の入力に移る
    // タップの中で入力欄にフォーカスするので、スマホでもキーボードが出る
    function tapBlank(n) {
        if (String(state.selected) === String(n)) {
            const box = root.querySelector('.box[data-num="' + n + '"]');
            box.scrollIntoView({ block: "nearest", inline: "center" });
            box.querySelector("input").focus();
        } else {
            select(n);
        }
    }

    // 選択の解除：空欄・上の四角・ボタン・遊び方の画面以外の場所（見えている漢字、熟語カードのすき間、余白など）をタップしたら解除する
    // 処理は root に付ける（iPhone の Safari では、処理を持たない要素のタップが document まで届かないことがあるため）
    // root は画面が作り直されても同じものが残るので、前の処理を外してから付け直す
    if (parentElement.puzzleOutsideTap) root.removeEventListener("click", parentElement.puzzleOutsideTap);
    parentElement.puzzleOutsideTap = (e) => {
        const target = e.target instanceof Element ? e.target : null;
        if (target && target.closest(".blank, .box, button, .overlay")) return;
        if (state.selected === null) return;
        state.selected = null;
        state.warning = "";
        state.confirm = false;
        state.backConfirm = false;
        render();
    };
    root.addEventListener("click", parentElement.puzzleOutsideTap);

    // 問題の部品の外（PCの左右の余白、スマホの「解答する」より下の余白など）のタップでも解除する
    // 部品の外には処理を持つ要素がないので、iPhone の Safari でも届く pointerup を document で受ける
    // （スクロールのために指を動かしたときは pointercancel になり、pointerup は来ないので解除しない）
    // 画面が作り直されても重ならないよう、前の処理を外してから付け直す。問題画面から移ったあとに届いたら処理を外す
    const doc = root.ownerDocument;
    if (parentElement.puzzleOuterTap) doc.removeEventListener("pointerup", parentElement.puzzleOuterTap);
    parentElement.puzzleOuterTap = (e) => {
        if (!root.isConnected) {
            doc.removeEventListener("pointerup", parentElement.puzzleOuterTap);
            return;
        }
        if (e.composedPath().includes(root)) return;   // 部品の中のタップは上の処理に任せる
        if (state.selected === null) return;
        state.selected = null;
        state.warning = "";
        state.confirm = false;
        state.backConfirm = false;
        render();
    };
    doc.addEventListener("pointerup", parentElement.puzzleOuterTap);

    function render() {
        root.querySelectorAll(".box").forEach((box) => {
            const n = box.dataset.num;
            const input = box.querySelector("input");
            if (document.activeElement !== input && parentElement.activeElement !== input) {
                input.value = state.answers[n] || state.drafts[n] || "";
            }
            box.classList.toggle("error", state.drafts[n] !== undefined);
            box.classList.toggle("selected", String(state.selected) === n);
        });
        // 遊び方の例題（.example）の空欄は問題とは別物なので書き直さない（1問目に最初から遊び方を開いたとき、例題の答えが消えていた）
        root.querySelectorAll(".blank").forEach((blank) => {
            if (blank.closest(".example")) return;
            const n = blank.dataset.num;
            blank.textContent = state.answers[n] || "";
            blank.classList.toggle("selected", String(state.selected) === n);
        });
        const hasError = Object.keys(state.drafts).length > 0;
        warning.textContent = state.warning || (hasError ? "漢字1文字で入力してください" : "");
        backButton.classList.toggle("confirm", state.backConfirm);
    }

    function select(n) {
        state.selected = n;
        state.warning = "";
        state.confirm = false;
        state.backConfirm = false;
        render();
    }

    // 入力状態から戻ったときにチェックする
    function check(n, raw) {
        const key = String(n);
        const value = raw.trim();
        if (value === "") {
            delete state.answers[key];
            delete state.drafts[key];
        } else if (/^\\p{Script=Han}$/u.test(value)) {
            state.answers[key] = value;
            delete state.drafts[key];
        } else {
            delete state.answers[key];
            state.drafts[key] = value;
        }
        state.warning = "";
        state.confirm = false;
        state.backConfirm = false;
        render();
    }

    // 解答するボタン
    submitButton.addEventListener("click", () => {
        state.backConfirm = false;
        // 漢字1文字でない入力が残っている間は解答させない
        if (Object.keys(state.drafts).length > 0) {
            state.warning = "漢字1文字で入力してください";
            state.confirm = false;
            render();
            return;
        }
        // 違う番号に同じ漢字が入っている間は解答させない（番号と漢字は1対1のため）
        const sameKanji = {};
        numbers.forEach((n) => {
            const kanji = state.answers[String(n)];
            if (kanji) (sameKanji[kanji] = sameKanji[kanji] || []).push(n);
        });
        const duplicated = Object.values(sameKanji).filter((list) => list.length > 1);
        if (duplicated.length > 0) {
            state.warning = "同じ漢字が使われています（"
                + duplicated.map((list) => list.join("番と") + "番").join("、") + "）";
            state.confirm = false;
            render();
            return;
        }
        // 未解答があれば1回目は警告だけ出し、もう一度押したら解答する
        const empty = numbers.filter((n) => !state.answers[String(n)]);
        if (empty.length > 0 && !state.confirm) {
            state.confirm = true;
            state.warning = "未解答があります（" + empty.join("、") + "番）\\nもう一度押すと解答します";
            render();
            return;
        }
        state.confirm = false;
        clearInterval(parentElement.puzzleTimer);
        setTriggerValue("submit", { answers: state.answers, seconds: elapsed() });
    });

    // 遊び方ボタン：開いた時刻を覚えて経過時間を止め、閉じたら止めていた時間を合計に足して再開する
    // 評価実験の流れの1問目で最初に開くとき（state.firstHelp）は、後ろの問題とタイマーが見えないよう画面いっぱいに広げ、
    // 下の「問題をはじめる」でだけ閉じる
    // 経過時間を止める。返す関数を呼ぶと、止めていた時間を合計に足して再開する（評価実験についてを開いたとき用）
    function pauseTimer() {
        if (state.pauseStart === null) state.pauseStart = Date.now();
        return () => {
            state.pausedMs += Date.now() - state.pauseStart;
            state.pauseStart = null;
            infoRow.time.textContent = formatTime(elapsed());
        };
    }

    function showHelp() {
        if (state.pauseStart === null) state.pauseStart = Date.now();
        // 最初に開くときだけ、ボタンの上に「あとからでも開ける」ことを添える（本文はスクロールするが、ボタンの周りは常に見える）
        const options = state.firstHelp
            ? { full: true, okLabel: "問題をはじめる", buttonOnly: true,
                footNote: "この画面は、問題画面の右上の「遊び方」からいつでも開けます" }
            : {};
        openOverlay(root, "遊び方", helpBody(), () => {
            state.pausedMs += Date.now() - state.pauseStart;
            state.pauseStart = null;
            state.firstHelp = false;
            infoRow.time.textContent = formatTime(elapsed());
        }, options);
    }
    helpButton.addEventListener("click", showHelp);
    // 遊び方を開いたまま画面が作り直されたときは、開いた状態に戻す
    if (state.pauseStart !== null) showHelp();

    // 戻るボタン：入力があるときは、1回目は警告だけ出し、もう一度押したら問題選択に戻る
    // 何も入力していないときは、警告なしですぐ戻る
    // 戻るときは、その時点の経過時間と入力（漢字1文字として入っているものだけ）を返す（評価実験の選び直しの記録に使う）
    backButton.addEventListener("click", () => {
        const hasInput = Object.keys(state.answers).length > 0 || Object.keys(state.drafts).length > 0;
        if (hasInput && !state.backConfirm) {
            state.backConfirm = true;
            state.confirm = false;
            state.warning = "入力は消えます。もう一度押すと戻ります";
            render();
            return;
        }
        state.backConfirm = false;
        setTriggerValue("back", { answers: state.answers, seconds: elapsed() });
    });

    render();
    return () => {
        clearInterval(parentElement.puzzleTimer);
        root.removeEventListener("click", parentElement.puzzleOutsideTap);
    };
}
"""

puzzle = st.components.v2.component("kanji_puzzle", html=HTML, css=CSS, js=JS)
