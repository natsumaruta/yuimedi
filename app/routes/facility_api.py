# 必要なモジュールをインポート
from flask import Blueprint, request, jsonify  # FlaskのBlueprint（ルート分割）と、HTTPリクエスト処理用ツール
from datetime import datetime  # 現在時刻の取得に使う
import sqlite3  # SQLiteデータベースに接続するための標準モジュール

# Blueprint（ルートのまとまり）を定義
# url_prefix="/api/facility" → すべてのAPIルートの先頭に /api/facility がつく
api_bp = Blueprint("facility_api", __name__, url_prefix="/api/facility")

# 曜日マッピング（0=月曜, 6=日曜）
WDMAP = {0: "月", 1: "火", 2: "水", 3: "木", 4: "金", 5: "土", 6: "日"}


# --- 関数：今開いている施設かどうかを判定 ---
def open_now_row(row, dt):
    """
    row: DBの1行（診療時間データ）
    dt: 現在の日時オブジェクト（datetime.now() で取得）

    → 現在の時刻が診療時間内なら True、そうでなければ False を返す
    """
    wd = WDMAP[dt.weekday()]  # 今日の曜日を「月」「火」などの文字に変換
    start = row["start"]  # 診療開始時刻（例: "09:00"）
    end = row["end"]  # 診療終了時刻（例: "17:00"）
    weekday = row["weekday"]  # データベース上の曜日を取得

    # 今日の曜日と一致するデータのみ対象
    if wd != weekday:
        return False

    if not start or not end:  # データが欠けていた場合はFalse（診療していない扱い）
        return False

    t = dt.strftime("%H:%M")  # 現在時刻を "09:30" のような文字列に変換

    # "24:00" のような終わり方をしていた場合、「23:59」に置き換える（比較できるようにする）
    end_fix = "23:59" if end == "24:00" else end

    # 現在時刻が診療時間の範囲内ならTrue
    return start <= t <= end_fix


# --- エンドポイント: /api/facility/search ---
@api_bp.route("/search")
def search():
    """
    施設検索API
    クエリパラメータ:
        dept=診療科名（例: 内科）
        kind=施設種別（hospital または clinic）
    戻り値:
        現在診療中の施設の情報をJSON形式で返す
    """
    dept = request.args.get("dept")  # URLパラメータ ?dept=内科 を取得
    kind = request.args.get("kind")  # URLパラメータ ?kind=hospital などを取得
    now = datetime.now()  # 現在の時刻を取得（診療中か判定するため）

    # SQLiteデータベースを開く
    con = sqlite3.connect("db.sqlite")
    con.row_factory = sqlite3.Row  # 結果を辞書のように扱えるようにする（r["name"]など）

    # SQLを実行（JOINで2つのテーブルを結合）
    # facilities：施設の基本情報
    # dept_hours：診療科ごとの曜日・時間データ
    # kindやdeptの値が指定されていれば絞り込みを行う
    cur = con.execute(
        """
        SELECT f.id, f.kind, f.name, f.addr, f.tel, f.lat, f.lng,
                h.dept_name, h.weekday, h.start, h.end
        FROM facilities f
        JOIN dept_hours h ON f.id = h.facility_id
        WHERE (? IS NULL OR f.kind = ?)
        AND (? IS NULL OR h.dept_name = ?)
    """,
        (kind, kind, dept, dept),  # SQL内の「?」に値を埋め込む
    )

    out = []  # 結果を入れるリスト

    # 1件ずつ取り出して処理
    for r in cur.fetchall():
        row = dict(r)  # Rowオブジェクト → 辞書型に変換
        if open_now_row(row, now):  # 現在の時間に営業しているか判定
            out.append(row)

    con.close()  # DBを閉じる

    # JSONとして返す
    return jsonify(out)
