from flask import Blueprint, session, request, jsonify, url_for, current_app, redirect
import json
import os

i18n_bp = Blueprint("i18n", __name__)


# ロケール取得関数（デコレータではなく通常の関数）
def get_locale():
    # 優先順位: セッション > URLパラメータ > デフォルト
    return session.get("lang") or request.args.get("lang") or "ja"


# 医療用語辞書を読み込み
locales_path = os.path.join(os.path.dirname(__file__), "..", "static", "locales", "medical_terms.json")

with open(locales_path, "r", encoding="utf-8") as f:
    MEDICAL_TERMS = json.load(f)


# 辞書から医療用語を返すAPI（例）
@i18n_bp.route("/term/<key>")
def get_term(key):
    lang = get_locale()
    return jsonify({"key": key, "value": MEDICAL_TERMS.get(lang, {}).get(key, key)})


# 言語切り替え
@i18n_bp.route("/set_lang", methods=["GET", "POST"])
def set_lang():
    """
    言語を切り替えるルート
    ?lang=xx で指定。?next=/foo で戻り先指定（省略時はリファラ or /）
    """
    lang_code = (request.values.get("lang") or "").strip().lower()
    supported = current_app.config.get("BABEL_SUPPORTED_LOCALES", ["ja"])

    # サポート対象外なら無視
    if lang_code in supported:
        session["lang"] = lang_code
    else:
        return jsonify({"error": f"Unsupported language: {lang_code}"}), 400

    # 戻り先URLを決定
    next_url = request.values.get("next") or request.referrer or url_for("index")

    # Ajax経由ならJSONを返す
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"message": f"言語を {lang_code} に切り替えました。"})

    # 通常アクセスならリダイレクト
    return redirect(next_url)
