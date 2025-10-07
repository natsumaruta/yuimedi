# loader.py（最新CSVを見つける＆読む）
from pathlib import Path
import pandas as pd
from settings import DATA_DIR, PREFIX, ENCODINGS


def latest_csv(prefix: str) -> Path | None:
    """data/ 以下から prefix_*.csv のうち最も新しい（更新日時が新しい）ものを返す"""
    files = sorted(DATA_DIR.glob(f"{prefix}_*.csv"), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def read_csv_auto(path: Path):
    """エンコーディング自動トライでCSV読込"""
    last_err = None
    for enc in ENCODINGS:
        try:
            return pd.read_csv(path, encoding=enc)
        except Exception as e:
            last_err = e
    raise last_err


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
