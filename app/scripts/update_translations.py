"""
•	新しく追加した日本語メッセージ（_("〇〇")）を自動で見つけて翻訳候補に追加できる。
•	既存の翻訳ファイルを更新・再コンパイルして、即時反映できる。
•	変更のあったファイルを検出してログ表示（どのHTML/Pythonを直したか確認できる）。

■本ファイルの使い方
プロジェクトのルートで（babel.cfg がある場所で）：(.venv) $ python update_translations.py
"""

import subprocess
import sys
import os
from pathlib import Path
from datetime import datetime


# --- 色付き出力 ---
class Colors:
    HEADER = "\033[95m"
    OKBLUE = "\033[94m"
    OKGREEN = "\033[92m"
    WARNING = "\033[93m"
    FAIL = "\033[91m"
    ENDC = "\033[0m"
    BOLD = "\033[1m"
    UNDERLINE = "\033[4m"


def log(message, color=Colors.OKBLUE):
    """色付きでログを出す"""
    print(f"{color}{message}{Colors.ENDC}")


def run_command(command):
    """コマンドを実行して結果を返す"""
    log(f"▶️ 実行中: {command}", Colors.HEADER)
    try:
        subprocess.run(command, shell=True, check=True)
    except subprocess.CalledProcessError:
        log(f"❌ エラーが発生しました: {command}", Colors.FAIL)
        sys.exit(1)


def get_recently_changed_files(base_path: Path, minutes: int = 30):
    """最近変更されたファイルを取得"""
    threshold = datetime.now().timestamp() - (minutes * 60)
    changed = []
    for path in base_path.rglob("*"):
        if path.suffix in [".py", ".html"]:
            if path.stat().st_mtime > threshold:
                changed.append(str(path))
    return changed


def main():
    log("🌍 翻訳ファイル自動更新ツールを起動します", Colors.BOLD)

    # 最近変更されたファイルを検出
    changed = get_recently_changed_files(Path("."), minutes=30)
    if changed:
        log("📝 最近変更されたファイル:", Colors.OKBLUE)
        for f in changed:
            log(f"   • {f}", Colors.OKGREEN)
    else:
        log("🔸 最近30分以内に変更されたファイルはありません。", Colors.WARNING)

    # Babelコマンド実行
    log("\n=== 翻訳抽出を開始 ===", Colors.BOLD)
    run_command("pybabel extract -F babel.cfg -o messages.pot .")

    log("\n=== 既存翻訳の更新 ===", Colors.BOLD)
    run_command("pybabel update -i messages.pot -d translations")

    log("\n=== 翻訳ファイルのコンパイル ===", Colors.BOLD)
    run_command("pybabel compile -d translations")

    log("\n✅ すべての翻訳ファイルが更新されました！", Colors.OKGREEN)


if __name__ == "__main__":
    main()
