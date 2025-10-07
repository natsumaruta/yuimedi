from flask import Blueprint, render_template, request, redirect, url_for, session
from flask_login import login_required, current_user
from datetime import datetime
from flask_babel import get_locale, _

# Blueprintを定義
symptom_bp = Blueprint("symptom", __name__, url_prefix="/symptom")

# 症状のプリセット（表示テキストは _() で多言語化）
SYMPTOMS = [
    ("fever", _("発熱")),
    ("cough", _("せき")),
    ("sore_throat", _("のどの痛み")),
    ("runny_nose", _("鼻水")),
    ("headache", _("頭痛")),
    ("nausea", _("吐き気")),
    ("vomit", _("嘔吐")),
    ("diarrhea", _("下痢")),
    ("fatigue", _("だるさ")),
    ("chest_pain", _("胸の痛み")),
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
def symptom_summary():
    data = session.get("symptom_form") or {}
    """入力内容をまとめたページ"""
    # 表示用にラベルへ変換
    key_to_label = {k: v for k, v in SYMPTOMS}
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
