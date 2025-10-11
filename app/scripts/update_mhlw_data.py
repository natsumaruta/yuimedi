# scripts/update_mhlw_data.py

import os
import sys
from pathlib import Path  # ファイルやフォルダのパスを扱いやすくするクラス
import sqlite3  # SQLiteデータベースへの接続（医療機関データ保存などに使う想定）
import pandas as pd  # CSVやデータ処理の定番ライブラリ
from datetime import datetime  # 日付・時刻の処理
import jaconv


# --- ここを一番上に追加（utils を見つけられるように） ---
# 現在のファイル（update_mhlw_data.py）があるフォルダのパスを取得
# __file__ = /app/scripts/update_mhlw_data.py
# dirname(__file__) = /app/scripts
# join("..") = /app
# ..：1つ上のフォルダ
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# app/ フォルダをモジュール検索リストに追加する
# すでに登録されていなければリストの先頭（優先順位が最も高い位置）に追加
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
# -----------------------------------------------------------ｓ-

from app.utils.loader import get_latest_sources, read_csv_auto
from app.utils.settings import DATA_DIR


WEEKDAYS = ["月", "火", "水", "木", "金", "土", "日", "祝"]


# CSVの中から、必要な列（ID・名称・住所・緯度経度など）を見つけて抜き出す
def pick_info_columns(df: pd.DataFrame) -> pd.DataFrame:

    cols = df.columns  # 元のデータに含まれる全ての列名を取得

    # 必要列だけ抽出（列名の揺れにできるだけ強く）
    def choose_name(*cands):
        """候補の中で最初に存在する“列名”を返す。無ければ None。"""
        for c in cands:
            if c in cols:
                return c
        return None

    # 出力用の空データフレームを準備
    out = pd.DataFrame()

    # choose_name関数で"ID"をみつけて、 列として out にコピー
    id_col = choose_name("ID")
    if not id_col:
        raise KeyError("ID列が見つかりません（例: ID ）")
    out["ID"] = df[id_col]

    # 各列名をまず特定してから代入（None の場合は空で埋める）
    name_col = choose_name("正式名称", "正式名", "名称", "医療機関名称")
    kana_col = choose_name("フリガナ", "正式名称（フリガナ）")
    romaji_col = choose_name("英語表記（ローマ字表記）", "ローマ字")
    addr_col = choose_name("所在地", "住所", "所在地住所")
    lat_col = choose_name("緯度", "所在地座標（緯度）", "緯度（JGD2000）")
    lng_col = choose_name("経度", "所在地座標（経度）", "経度（JGD2000）")
    prefectures_col = choose_name("都道府県コード")
    city_col = choose_name("市区町村コード")
    url_col = choose_name(
        "ホームページ", "URL", "ＵＲＬ", "案内用ホームページアドレス", "薬局のホームページアドレス"
    )

    # 　ここに休診日などを追加

    # フリガナ列があれば → ひらがな変換して追加
    if kana_col:
        out["name_kana"] = df[kana_col].fillna("").apply(lambda x: jaconv.kata2hira(str(x)))
    else:
        out["name_kana"] = ""

    # 代入（スカラーはブロードキャストされるのでOK）
    out["name"] = df[name_col] if name_col else ""
    out["kana"] = df[kana_col] if kana_col else ""
    out["romaji"] = df[romaji_col] if romaji_col else ""
    out["addr"] = df[addr_col] if addr_col else ""

    # 緯度経度は数値化（列が無ければ None）
    out["lat"] = pd.to_numeric(df[lat_col], errors="coerce") if lat_col else None
    out["lng"] = pd.to_numeric(df[lng_col], errors="coerce") if lng_col else None

    out["prefectures"] = df[prefectures_col] if prefectures_col else ""
    out["city"] = df[city_col] if city_col else ""
    out["url"] = df[url_col] if url_col else ""

    return out  # 加工済みの新しいDataFrameを返す

    """
    横持ちの診療時間（{曜日}_診療開始時間 等）を
    縦持ち（曜日ごと1行）に展開する。
    期待する WEEKDAYS 例: ["月","火","水","木","金","土","日"]
    """


def melt_hours(df: pd.DataFrame) -> pd.DataFrame:
    base = df[["ID", "診療科目コード", "診療科目名"]].copy()
    rows = []
    for _, r in base.iterrows():  # 各施設×診療科の行をループ
        for wd in WEEKDAYS:
            row = {
                "facility_id": r["ID"],
                "dept_code": r["診療科目コード"],
                "dept_name": r["診療科目名"],
                "weekday": wd,
                "start": df.get(f"{wd}_診療開始時間", pd.Series([None]))[_],
                "end": df.get(f"{wd}_診療終了時間", pd.Series([None]))[_],
                "r_start": df.get(f"{wd}_外来受付開始時間", pd.Series([None]))[_],
                "r_end": df.get(f"{wd}_外来受付終了時間", pd.Series([None]))[_],
            }
            if any([row["start"], row["end"], row["r_start"], row["r_end"]]):
                rows.append(row)
    return pd.DataFrame(rows)


# テーブル作成と索引（インデックス）作成

def upsert(con, df_fac: pd.DataFrame, kind: str, df_hours: pd.DataFrame):
    # 1) 施設テーブルを作る（なければ）
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS facilities (
            id TEXT PRIMARY KEY,
            kind TEXT, name TEXT, name_kana TEXT, kana TEXT, romaji TEXT,
            prefectures TEXT, city TEXT, addr TEXT, lat REAL, lng REAL, url TEXT,
            updated_at TEXT
        )
    """
    )
    # 2) 診療時間テーブルを作る（なければ）
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS dept_hours (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            facility_id TEXT, dept_code TEXT, dept_name TEXT,
            weekday TEXT, start TEXT, end TEXT, r_start TEXT, r_end TEXT
        )
    """
    )
    # 3) インデックス（検索を速くする“索引”）
    con.execute("CREATE INDEX IF NOT EXISTS idx_fac_kind   ON facilities(kind)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_hours_fac  ON dept_hours(facility_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_hours_dept ON dept_hours(dept_name)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_hours_week ON dept_hours(weekday)")

    # 4) facilities upsert（簡易：同一ID削除→再insert）
    if not df_fac.empty:
        df = df_fac.copy()

        # ① IDを正規化＆欠損/空を除外
        df = df[df["ID"].notna()]
        df["ID"] = df["ID"].astype(str).str.strip()
        df = df[df["ID"] != ""]

        # ② 同一IDなら「name_kana 非空」→「kana 非空」→その他 の順で優先
        def non_empty(s):
            return s.fillna("").astype(str).str.strip()

        df["_nk_empty"] = non_empty(df.get("name_kana", pd.Series(""))).eq("")  # 空なら True
        df["_k_empty"] = non_empty(df.get("kana", pd.Series(""))).eq("")

        df = df.sort_values(by=["ID", "_nk_empty", "_k_empty"], ascending=[True, True, True])
        df = df.drop_duplicates(subset=["ID"], keep="first")
        df = df.drop(columns=[c for c in ["_nk_empty", "_k_empty"] if c in df.columns])

        # ③ 既存レコードを今回のIDだけ先に削除
        ids = tuple(df["ID"].unique().tolist())
        if ids:
            qm = ",".join("?" for _ in ids)
            con.execute(f"DELETE FROM facilities WHERE id IN ({qm})", ids)

        # ④ メタ列付与＆列名合わせて挿入
        df["kind"] = kind
        df["updated_at"] = datetime.now().isoformat(timespec="seconds")  # ← ここ直した！
        df.rename(columns={"ID": "id"}, inplace=True)

        df[
            [
                "id",
                "kind",
                "name",
                "name_kana",
                "kana",
                "romaji",
                "addr",
                "lat",
                "lng",
                "prefectures",
                "city",
                "url",
                "updated_at",
            ]
        ].to_sql("facilities", con, if_exists="append", index=False)

    # 5) dept_hours upsert
    if not df_hours.empty:
        ids2 = tuple(df_hours["facility_id"].unique().tolist())
        if ids2:
            qm = ",".join("?" for _ in ids2)
            con.execute(f"DELETE FROM dept_hours WHERE facility_id IN ({qm})", ids2)

        df_hours.to_sql("dept_hours", con, if_exists="append", index=False)


EMPTY_HOURS = pd.DataFrame(
    columns=["facility_id", "dept_code", "dept_name", "weekday", "start", "end", "r_start", "r_end"]
)


def main():
    src = get_latest_sources()
    print("🗂 get_latest_sources:", src)
    con = sqlite3.connect("mhlw.sqlite")
    try:
        # 病院
        if src["hospital"]["info"] and src["hospital"]["hours"]:
            print("🏥 hospital 読み込み開始")
            fac = pick_info_columns(read_csv_auto(src["hospital"]["info"]))
            print(f"  ↳ fac rows: {len(fac)}")
            hrs = melt_hours(read_csv_auto(src["hospital"]["hours"]))
            print(f"  ↳ hrs rows: {len(hrs)}")
            upsert(con, fac, "hospital", hrs)

        # 診療所（info が None なので今回はスキップされる想定）
        if src["clinic"]["info"] and src["clinic"]["hours"]:
            print("🏥 clinic 読み込み開始")
            fac = pick_info_columns(read_csv_auto(src["clinic"]["info"]))
            print(f"  ↳ fac rows: {len(fac)}")
            hrs = melt_hours(read_csv_auto(src["clinic"]["hours"]))
            print(f"  ↳ hrs rows: {len(hrs)}")
            upsert(con, fac, "clinic", hrs)
        else:
            print("⚠️ clinic: info CSV が見つからないためスキップ")

        # 歯科
        if src["dental"]["info"] and src["dental"]["hours"]:
            print("🦷 dental 読み込み開始")
            fac = pick_info_columns(read_csv_auto(src["dental"]["info"]))
            print(f"  ↳ fac rows: {len(fac)}")
            hrs = melt_hours(read_csv_auto(src["dental"]["hours"]))
            print(f"  ↳ hrs rows: {len(hrs)}")
            upsert(con, fac, "dental", hrs)

        # 薬局（hours なし）
        if src["pharmacy"]:
            print("💊 pharmacy 読み込み開始")
            fac = pick_info_columns(read_csv_auto(src["pharmacy"]))
            print(f"  ↳ fac rows: {len(fac)}")
            upsert(con, fac, "pharmacy", EMPTY_HOURS)

        con.commit()
        print("✅ インポート更新 完了")
    except Exception as e:
        print("❌ インポート中にエラー:", repr(e))
        raise
    finally:
        con.close()


if __name__ == "__main__":
    main()
