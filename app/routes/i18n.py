# app/routes/i18n.py
from flask import Blueprint, request, jsonify, current_app, session, redirect, url_for
from flask_babel import get_locale
import json, os

i18n_bp = Blueprint("i18n", __name__, url_prefix="/i18n")


def _load_json(rel_path: str):
    base = current_app.root_path  # app/ を指す
    path = os.path.join(base, "static", "locales", rel_path)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@i18n_bp.get("/departments")
def get_departments():
    # 1) 言語の決定（?lang=xx があれば優先、なければ Babel の現在ロケール）
    lang = request.args.get("lang") or str(get_locale() or "ja")

    # 2) JSON 読み込み（形式: {"ja": {...}, "en": {...}, ...}）
    data = _load_json("dept_labels.json")

    # 3) フォールバック（指定言語が無ければ ja → en の順に）
    labels = data.get(lang) or data.get("ja") or data.get("en") or {}

    # 4) 念のため、コード順を固定した配列も返す（UIで並び替えたい時に使える）
    ordered = [{"code": k, "label": v} for k, v in labels.items()]

    return jsonify({"lang": lang, "items": ordered})


# 言語切り替えルートを追加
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
