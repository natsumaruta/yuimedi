"""
■auth.pyの役割
flask_loginはここではインポートして利用するだけ。
ログイン/ログアウトなどの処理を行う。
■Blueprint
Flaskでルート（URLの処理）やビュー、テンプレート、静的ファイルなどを「機能ごと」にまとめる仕組み
"""

# request:フォームからのデータを受け取る
# redirect:未入力確認
# flash:フラッシュメッセージ
from flask import Blueprint, render_template, request, redirect, flash, url_for
from flask_login import login_user, logout_user, current_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash  # ハッシュ化
from peewee import IntegrityError
from uuid import uuid4
from datetime import datetime
from config import User, PasswordResetToken

auth_bp = Blueprint("auth", __name__)


# ユーザー登録フォームの表示・登録処理
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        # データの検証
        if not request.form["name"] or not request.form["password"] or not request.form["email"]:
            flash("未入力の項目があります。")
            return redirect(request.url)
        # 重複確認(name)
        if User.select().where(User.name == request.form["name"]):
            flash("その名前はすでに使われています。")
            return redirect(request.url)
        # 重複確認(email)
        if User.select().where(User.email == request.form["email"]):
            flash("そのメールアドレスはすでに使われています。")
            return redirect(request.url)

        try:
            # ユーザー登録
            User.create(
                name=request.form["name"],
                email=request.form["email"],
                password=generate_password_hash(request.form["password"]),
            )
            return render_template("index.html")
        except IntegrityError as e:
            flash(f"{e}")

    return render_template("register.html")


# ログインフォームの表示
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        # データの検証
        if not request.form["password"] or not request.form["email"]:
            flash("未入力の項目があります。")
            return redirect(request.url)

        # ここでユーザーを認証し、OKならログインする
        user = User.select().where(User.email == request.form["email"]).first()
        if user is not None and check_password_hash(user.password, request.form["password"]):
            login_user(user)
            flash(f"ようこそ！ {user.name} さん")
            return redirect(url_for("auth.login"))

        # NGならフラッシュメッセージを設定
        flash("認証に失敗しました")
    return render_template("login.html")


# ログアウト処理
@auth_bp.route("/logout")
@login_required
def logout():

    # ログインしていない場合の処理
    if not current_user.is_authenticated:
        return "ログインしていません"

    # ログインしていた場合の処理
    logout_user()
    flash("ログアウトしました！")
    return redirect(url_for("auth.login"))


# ユーザー削除処理
@auth_bp.route("/unregister")
@login_required
def unregister():
    current_user.delete_instance()
    logout_user()
    return redirect(url_for("auth.login"))


"""
パスワードリセット処理
■流れ（現在の実装イメージ）
1.ユーザーがメールを入力してリセットをリクエスト
2.DBのusersからメールでユーザーを検索
3.見つかったら一意なトークンを生成してpassword_reset_tokensに保存
4.リセットURL（例: /password-reset/<token>）を作成
5.今は「メール送信の代わりに」そのURLをコンソールに出力
6.ユーザーはURLにアクセスして新パスワードを設定
7.成功したらトークンは破棄
"""


@auth_bp.route("/password-reset/request", methods=["GET", "POST"])
def password_reset_request():
    if request.method == "POST":
        email = request.form["email"]
        user = User.get_or_none(User.email == email)
        if user:
            token = str(uuid4())
            PasswordResetToken.create(user=user, token=token)
            reset_url = url_for("auth.password_reset", token=token, _external=True)
            print(f"[DEBUG] Reset URL: {reset_url}")  # まずはメール代わりにコンソール出力
        flash("パスワード再設定用の案内を送信しました（存在するメールの場合）。")
        return redirect(url_for("auth.login"))
    return render_template("password_reset_request.html")


@auth_bp.route("/password-reset/<token>", methods=["GET", "POST"])
def password_reset(token):
    prt = PasswordResetToken.get_or_none(PasswordResetToken.token == token)
    if not prt or prt.expires_at < datetime.now():
        flash("リンクが無効または期限切れです。")
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        new_password = request.form["password"]
        user = prt.user
        user.password = generate_password_hash(new_password)
        user.save()
        prt.delete_instance()  # 1回使ったら無効化
        flash("パスワードを更新しました。ログインしてください。")
        return redirect(url_for("auth.login"))

    return render_template("password_reset.html", token=token)
