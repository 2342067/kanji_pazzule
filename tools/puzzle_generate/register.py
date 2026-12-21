"""
output フォルダにある問題ファイル（generate.py で出力したCSV）を DB に登録し、登録したファイルを record フォルダへ移すスクリプト。

【フォルダ運用】
    output/       登録する問題のCSVを置く場所（generate.py の出力先。登録後は record へ移る）
    record/       DBに登録している問題のCSVの控え
    record/old/   置き換えられた古い問題のCSVを移す場所（このフォルダは手動で作っておく）

実行すると:
    1. output フォルダ内のCSVをすべて読み込む
       教科はファイル名の先頭（rika_ / shakai_ / kyoyo_）で判断する
    2. 次の場合は、DBもファイルも変更せずに中止する
       - record/old フォルダがない
       - ファイル名の先頭が rika_ / shakai_ / kyoyo_ のどれでもない
       - ファイル名の教科と、CSV内の分野が違う行がある
       - 熟語が words テーブルのその教科に登録されていない
       - 熟語の難度が、問題の難度より高い
    3. 同じ条件（教科・難度・語数）の中に同じ問題が複数あった場合は1つだけ残す
    4. 条件ごとに、既存の問題を削除してよいか確認する（y で実行）
       output にない条件の問題は変更しない
    5. 条件ごとに既存の問題を削除し、output の問題を questions と question_words に登録する
    6. DBへの登録が終わったら、ファイルを移す
       a. record にあるCSVのうち、今回置き換えた条件の問題を含むものを record/old へ移す
       b. output のCSVを record へ移す
       移す先に同じ名前のファイルがある場合は、名前の最後に _2、_3 … を付ける

使い方:
    tools/puzzle_generate フォルダで python register.py
"""

import csv
import os
import shutil
import sqlite3

FIELD_BY_CODE = {"rika": "理科", "shakai": "社会", "kyoyo": "教養"}

# ==== パス ====
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(os.path.dirname(SCRIPT_DIR))
DB_PATH = os.path.join(PROJECT_DIR, "puzzle.db")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "output")
RECORD_DIR = os.path.join(SCRIPT_DIR, "record")
OLD_DIR = os.path.join(RECORD_DIR, "old")


def collect_csv_paths(folder):
    """フォルダ内のCSVファイル一覧を取得する（サブフォルダは見ない）"""
    if not os.path.isdir(folder):
        return []
    return sorted(
        os.path.join(folder, name)
        for name in os.listdir(folder)
        if name.lower().endswith(".csv") and os.path.isfile(os.path.join(folder, name))
    )


def field_from_filename(path):
    """ファイル名の先頭（rika_ / shakai_ / kyoyo_）から教科名を返す。判断できなければ None"""
    code = os.path.basename(path).split("_")[0]
    return FIELD_BY_CODE.get(code)


def parse_data(text):
    """データ列（熟語:位置-番号,位置-番号|...）を [(熟語, [(位置, 番号), ...]), ...] に変換する"""
    entries = []
    for part in text.split("|"):
        word, blanks_text = part.split(":")
        blanks = []
        for blank in blanks_text.split(","):
            if blank:
                position, number = blank.split("-")
                blanks.append((int(position), int(number)))
        entries.append((word, blanks))
    return entries


def load_questions(path):
    """問題ファイルを読み込み、[(分野, 難度, 語数, データ), ...] を返す（1行目は見出し）"""
    questions = []
    with open(path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row.get("データ"):
                continue
            questions.append((
                row["分野"],
                int(row["難度"]),
                int(row["語数"]),
                row["データ"],
            ))
    return questions


def conditions_in_file(path):
    """問題ファイルに含まれる条件（教科・難度・語数）の集合を返す"""
    return {(field, difficulty, word_count) for field, difficulty, word_count, _data in load_questions(path)}


def move_file(path, folder):
    """ファイルを folder へ移す。同じ名前があれば、名前の最後に _2、_3 … を付ける。移した先のパスを返す"""
    base, ext = os.path.splitext(os.path.basename(path))
    destination = os.path.join(folder, base + ext)
    suffix = 2
    while os.path.exists(destination):
        destination = os.path.join(folder, f"{base}_{suffix}{ext}")
        suffix += 1
    shutil.move(path, destination)
    return destination


def main():
    if not os.path.isdir(OLD_DIR):
        print(f"{OLD_DIR} がありません。フォルダを作ってから、もう一度実行してください。")
        return

    paths = collect_csv_paths(OUTPUT_DIR)
    if not paths:
        print(f"{OUTPUT_DIR} に登録する問題のCSVがありません。")
        return

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    errors = []
    questions_by_condition = {}   # (教科, 難度, 語数) -> [データ文字列, ...]（重複なし）
    duplicate_count = 0

    for path in paths:
        filename = os.path.basename(path)
        field = field_from_filename(path)
        if field is None:
            errors.append(f"{filename}: ファイル名から教科を判断できません（先頭は rika_ / shakai_ / kyoyo_）")
            continue

        cur.execute("SELECT word, difficulty FROM words WHERE field=?", (field,))
        word_difficulty = dict(cur.fetchall())

        loaded = load_questions(path)
        print(f"読み込み: {filename}（{field}、{len(loaded)}問）")

        for line_no, (row_field, difficulty, word_count, data) in enumerate(loaded, start=2):
            if row_field != field:
                errors.append(f"{filename} {line_no}行目: 分野が「{row_field}」で、ファイル名の教科（{field}）と違います")
                continue
            for word, _blanks in parse_data(data):
                if word not in word_difficulty:
                    errors.append(f"{filename} {line_no}行目: 「{word}」が{field}の語に登録されていません")
                elif word_difficulty[word] > difficulty:
                    errors.append(
                        f"{filename} {line_no}行目: 「{word}」の難度（{word_difficulty[word]}）が"
                        f"問題の難度（{difficulty}）より高くなっています"
                    )
            bucket = questions_by_condition.setdefault((field, difficulty, word_count), [])
            if data in bucket:
                duplicate_count += 1
                continue
            bucket.append(data)

    if errors:
        print("登録できない問題があります。")
        for message in errors:
            print(f"  {message}")
        print("中止しました。DBもファイルも変更していません。")
        conn.close()
        return

    if duplicate_count:
        print(f"同じ問題が{duplicate_count}問あったため、1つずつにまとめました。")

    # ---- 置き換えの確認 ----
    for (field, difficulty, word_count), questions in sorted(questions_by_condition.items()):
        cur.execute(
            "SELECT COUNT(*) FROM questions WHERE field=? AND difficulty=? AND word_count=?",
            (field, difficulty, word_count)
        )
        existing = cur.fetchone()[0]
        print(f"{field}・難度{difficulty}・{word_count}語: 既存の問題{existing}問を削除して、{len(questions)}問を登録します。")
    answer = input("実行しますか？（y で実行）> ").strip()
    if answer != "y":
        print("中止しました。DBもファイルも変更していません。")
        conn.close()
        return

    # ---- 条件ごとに置き換えて登録 ----
    word_ids_by_field = {}
    for (field, difficulty, word_count), questions in questions_by_condition.items():
        if field not in word_ids_by_field:
            cur.execute("SELECT word, id FROM words WHERE field=?", (field,))
            word_ids_by_field[field] = dict(cur.fetchall())
        word_ids = word_ids_by_field[field]

        cur.execute("""
            DELETE FROM question_words
            WHERE question_id IN (SELECT id FROM questions WHERE field=? AND difficulty=? AND word_count=?)
        """, (field, difficulty, word_count))
        cur.execute(
            "DELETE FROM questions WHERE field=? AND difficulty=? AND word_count=?",
            (field, difficulty, word_count)
        )

        for data in questions:
            cur.execute(
                "INSERT INTO questions (field, difficulty, word_count) VALUES (?, ?, ?)",
                (field, difficulty, word_count)
            )
            question_id = cur.lastrowid
            for word, blanks in parse_data(data):
                for position, number in blanks:
                    cur.execute(
                        "INSERT INTO question_words (question_id, word_id, blank_position, blank_number) VALUES (?, ?, ?, ?)",
                        (question_id, word_ids[word], position, number)
                    )

    conn.commit()
    conn.close()
    for (field, difficulty, word_count), questions in sorted(questions_by_condition.items()):
        print(f"{field}・難度{difficulty}・{word_count}語: {len(questions)}問を登録しました")

    # ---- ファイルを移す（DBへの登録が終わってから） ----
    replaced = set(questions_by_condition)
    for path in collect_csv_paths(RECORD_DIR):
        if conditions_in_file(path) & replaced:
            destination = move_file(path, OLD_DIR)
            print(f"record/old へ移しました: {os.path.basename(destination)}")
    for path in paths:
        destination = move_file(path, RECORD_DIR)
        print(f"record へ移しました: {os.path.basename(destination)}")


if __name__ == "__main__":
    main()
