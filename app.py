"""
■app.pyの役割
LoginManagerをインポートして初期化
"""

from flask import Flask, render_template, redirect, url_for
from flask_login import LoginManager
from routes import auth_bp
from config import User

app = Flask(__name__)
app.secret_key = "secret"

login_manager = LoginManager(
    app
)  # flask_loginの管理役（ログイン状態の管理や保護機能）を、このアプリappに紐づけて使えるようにする初期化
login_manager.login_view = (
    "auth.login"  # 未ログインの人が「ログインが必要なページ」を開いたときにroutes/auth.pyのlogin関数に案内
)


# Flask-Loginがユーザー情報を取得するためのメソッド
@login_manager.user_loader
def load_user(user_id):
    return User.get_by_id(user_id)


# ログインしていないとアクセスできないページにアクセスがあった場合の処理
@login_manager.unauthorized_handler
def unauthorized_handler():
    return redirect(url_for("login"))


app.register_blueprint(auth_bp)


@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=True)
