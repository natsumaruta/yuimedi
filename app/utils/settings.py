# settings.py
import os
from pathlib import Path  # ファイルパス操作を便利にする
from dotenv import load_dotenv

load_dotenv()  # .env から読み込み（任意）

# utilsが置かれているディレクトリからappディレクトリまでをプロジェクトおベースフォルダと認識
BASE_DIR = Path(__file__).resolve().parents[2]

# DATA_DIR という環境変数が .env に設定されていればそれを使う。
# 設定されていなければ、デフォルトで BASE_DIR/data を使う。
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))

# 最新ファイルの自動検出に使う接頭辞
PREFIX = {
    "hospital_info": "01-1_hospital_facility_info",
    "hospital_hours": "01-2_hospital_speciality_hours",
    "clinic_info": "02-1_clinic_facility_info",
    "clinic_hours": "02-2_clinic_speciality_hours",
    "dental_info": "03-1_dental_facility_info",
    "dental_hours": "03-2_dental_speciality_hours",
    "maternity": "04_maternity_home",
    "pharmacy": "05_pharmacy",
}

# 読み込み時に使う**文字コードの候補リスト**
ENCODINGS = ["utf-8-sig", "cp932", "utf-8"]
