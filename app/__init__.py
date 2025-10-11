# app / __init__.py
"""
■app.pyの役割
LoginManagerをインポートして初期化
Babelの初期化:PythonのFlaskで多言語対応(i18n, l10n)をするためのライブラリ
"""
import os
from flask import Flask, render_template, redirect, url_for, session, request
from flask_login import LoginManager
from flask_babel import Babel, get_locale as get_babel_locale
from app.config import User

babel = Babel()


def create_app():
    app = Flask(__name__)
    app.secret_key = "secret"

    # --- Flask-Babel設定 ---
    # デフォルトとして使用されるロケール（言語と地域の組み合わせ）
    app.config["BABEL_DEFAULT_LOCALE"] = "ja"
    # アプリケーションがサポートするロケールのリスト
    app.config["BABEL_SUPPORTED_LOCALES"] = ["ja", "en", "vi", "zh"]
    # アプリケーションでデフォルトとして使用されるタイムゾーンを**「アジア/東京」**に設定
    app.config["BABEL_DEFAULT_TIMEZONE"] = "Asia/Tokyo"
    # 翻訳ディレクトリの場所をプロジェクト直下のtranslationsに明示
    app.config["BABEL_TRANSLATION_DIRECTORIES"] = os.path.join(os.path.dirname(app.root_path), "translations")

    # selector関数を引数で渡す（デコレータ使わない）
    def _select_locale():
        """ユーザーの言語を決定"""
        # 1. セッションに言語設定があればそれを使用
        # 2. クエリパラメータ(e.g., ?lang=en)に言語設定があればそれを使用
        # 3. どちらもなければデフォルトロケールを使用
        return session.get("lang") or request.args.get("lang") or app.config["BABEL_DEFAULT_LOCALE"]

    # Babel初期化（アプリ全体に1回だけ）
    babel.init_app(app, locale_selector=_select_locale)

    # --- Flask-Login設定 ---
    login_manager = LoginManager(app)  # flask_loginの初期化
    login_manager.login_view = "auth.login"  # 未ログインの人が「ログインが必要なページ」を開いたときにroutes/auth.pyのlogin関数に案内

    # Flask-Loginがユーザー情報を取得するためのメソッド
    @login_manager.user_loader
    def load_user(user_id):
        return User.get_by_id(user_id)

    # ログインしていないとアクセスできないページにアクセスがあった場合の処理
    @login_manager.unauthorized_handler
    def unauthorized_handler():
        return redirect(url_for("auth.login"))

    # Blueprint登録
    from app.routes.auth import auth_bp
    from app.routes.i18n import i18n_bp
    from app.routes.onboarding import onboarding_bp
    from app.routes.symptom import symptom_bp
    from app.routes.facility_api import facility_api
    from app.routes.facility_web import facility_web
    from app.routes.map import map_bp
    from app.routes.facility_api_simple import facility_api_simple

    app.register_blueprint(auth_bp)
    app.register_blueprint(i18n_bp)
    app.register_blueprint(onboarding_bp)
    app.register_blueprint(symptom_bp)
    app.register_blueprint(facility_api)
    app.register_blueprint(facility_web)
    app.register_blueprint(map_bp)
    app.register_blueprint(facility_api_simple)

    # トップページルート
    @app.route("/")
    def index():
        current_locale = get_babel_locale()
        print(f"Current Locale: {current_locale}")
        return render_template("index.html")

    return app
