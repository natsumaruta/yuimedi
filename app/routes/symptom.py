from flask import Blueprint, render_template, request, redirect, url_for, session
from flask_login import login_required, current_user
from datetime import datetime
from flask_babel import get_locale, _, lazy_gettext as _l

# Blueprintを定義
symptom_bp = Blueprint("symptom", __name__, url_prefix="/symptom")

# 症状のプリセット（表示テキストは _() で多言語化）
SYMPTOMS = [
    ("fever", _l("発熱")),
    ("cough", _l("せき")),
    ("sore_throat", _l("のどの痛み")),
    ("runny_nose", _l("鼻水")),
    ("headache", _l("頭痛")),
    ("nausea", _l("吐き気")),
    ("vomit", _l("嘔吐")),
    ("diarrhea", _l("下痢")),
    ("fatigue", _l("だるさ")),
    ("chest_pain", _l("胸の痛み")),
]


# --- 症状入力ページ ---
@symptom_bp.route("/input", methods=["GET", "POST"], endpoint="input")
@login_required
def input_symptom():
    """体調・症状入力ページ"""
    if request.method == "POST":
        # multi-select
        selected = request.form.getlist("symptoms")
        # 追加項目
        onset = request.form.get("onset") or ""  # 発症日時
        temp = request.form.get("temperature") or ""  # 体温
        note = request.form.get("note") or ""  # 自由記載
        # セッションに保存（DBは後で）
        session["symptom_form"] = {
            "selected": selected,
            "onset": onset,
            "temperature": temp,
            "note": note,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
        }
        return redirect(url_for("symptom.summary"))

    return render_template("symptom/input.html", get_locale=get_locale, _=_)


# --- 症状まとめページ（医療者向けプレビュー） ---
@symptom_bp.route("/summary", methods=["GET"], endpoint="summary")
@login_required
def symptom_summary():
    data = session.get("symptom_form") or {}
    """入力内容をまとめたページ"""
    # 表示用にラベルへ変換
    key_to_label = {k: str(v) for k, v in SYMPTOMS}
    labels = [key_to_label.get(k, k) for k in data.get("selected", [])]
    return render_template(
        "symptom/summary.html", data=data, labels=labels, user=current_user, get_locale=get_locale, _=_
    )


# --- 夜間・救急受診ページ ---
@symptom_bp.route("/emergency", methods=["GET"], endpoint="emergency")
@login_required
def emergency():
    """夜間・救急案内ページ"""
    return render_template("symptom/emergency.html", get_locale=get_locale, _=_)
