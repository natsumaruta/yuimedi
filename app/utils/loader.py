# loader.py（最新CSVを見つける＆読む）
from pathlib import Path
import pandas as pd
from .settings import DATA_DIR, PREFIX, ENCODINGS


# latest：最新
# 指定した prefix のCSVのうち最新ファイルを見つける
def latest_csv(prefix: str) -> Path | None:
    """data/ 以下で prefix_*.csv のうち最も新しいものを返す"""
    csv_files = list(DATA_DIR.glob(f"{prefix}_*.csv"))
    # f.stat().st_mtime（更新時刻）を比較して最新を1件返す
    return max(csv_files, key=lambda f: f.stat().st_mtime, default=None)


# 文字コードを自動判別して安全に読む
def read_csv_auto(path: Path):
    """
    文字コードを自動判別して安全に読む
    1️⃣ utf-8-sig で試す
    2️⃣ ダメなら cp932 で再挑戦
    3️⃣ 最後に utf-8 を試す
    """

    encodings = ["utf-8-sig", "cp932", "utf-8"]
    last_err = None

    for enc in encodings:
        try:
            return pd.read_csv(path, encoding=enc, low_memory=False)
        except Exception as e:
            last_err = e  # 最後のエラーを記録しておく
            continue  # 次のエンコードで再挑戦

    # 全部失敗したら最後のエラーを再発生
    raise last_err


# dataフォルダの中から、医療機関ごとの最新CSVファイルのパスをまとめて取得す
def get_latest_sources() -> dict:
    """利用するCSVの最新ファイルパスを辞書で返す（無ければNone）"""
    return {
        "hospital": {
            "info": latest_csv(PREFIX["hospital_info"]),
            "hours": latest_csv(PREFIX["hospital_hours"]),
        },
        "clinic": {
            "info": latest_csv(PREFIX["clinic_info"]),
            "hours": latest_csv(PREFIX["clinic_hours"]),
        },
        "dental": {
            "info": latest_csv(PREFIX["dental_info"]),
            "hours": latest_csv(PREFIX["dental_hours"]),
        },
        "maternity": latest_csv(PREFIX["maternity"]),
        "pharmacy": latest_csv(PREFIX["pharmacy"]),
    }
