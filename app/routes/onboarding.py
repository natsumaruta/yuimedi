"""
■onboarding.pyの役割
初回登録時にユーザーを案内する流れ
onboarding ：「新しい利用者を迎え入れて使い方を案内すること」
"""

# routes/onboarding.py
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_babel import get_locale, _
from flask_login import current_user
from app.config import Profile
from datetime import datetime


onboarding_bp = Blueprint("onboarding", __name__, url_prefix="/onboarding")


# 言語選択画面
@onboarding_bp.route("/language")
def language_select():
    return render_template("onboarding/language_select.html", get_locale=get_locale, _=_)


# プロフィール設定画面
@onboarding_bp.route("/profile", methods=["GET", "POST"])
def profile_setup():
    if request.method == "POST":
        # プロフィール情報を保存
        try:
            # 既存のプロフィールがあるかチェック
            profile = Profile.get_or_none(Profile.user == current_user.id)

            # 日付文字列を変換
            birth_str = request.form.get("birth")
            birth = datetime.strptime(birth_str, "%Y-%m-%d").date() if birth_str else None

            if profile:
                # 既存のプロフィールを更新
                profile.gender = request.form.get("gender")
                profile.birth = birth
                profile.medical_history = request.form.get("medical_history")
                profile.allergy = request.form.get("allergy")
                profile.municipality = request.form.get("municipality")
                profile.save()
            else:
                # 新しいプロフィールを作成
                Profile.create(
                    user=current_user,
                    gender=request.form.get("gender"),
                    birth=birth,
                    medical_history=request.form.get("medical_history"),
                    allergy=request.form.get("allergy"),
                    municipality=request.form.get("municipality"),
                )

            flash("プロフィールが保存されました！", "success")
            return redirect(url_for("onboarding.onboarding_complete"))

        except Exception as e:
            flash(f"エラーが発生しました: {str(e)}", "error")

    return render_template("onboarding/profile_setup.html", get_locale=get_locale, _=_)


@onboarding_bp.route("/complete")
def onboarding_complete():
    return render_template("onboarding/complete.html", get_locale=get_locale, _=_)
