from flask_login import UserMixin
from peewee import (
    SqliteDatabase,
    Model,
    IntegerField,
    CharField,
    TextField,
    DateTimeField,
    ForeignKeyField,
    DateField,
)

# Python標準の日時クラス
from datetime import date, datetime, timedelta

db = SqliteDatabase("db.sqlite")


# ユーザー登録クラス
class User(UserMixin, Model):
    id = IntegerField(primary_key=True)
    name = CharField(unique=True)
    email = CharField(unique=True)
    password = TextField()
    language = CharField(default="ja")  # ← ここでユーザーの言語を保持
    created_at = DateTimeField(default=datetime.now)
    updated_at = DateTimeField(default=datetime.now)

    class Meta:
        database = db
        table_name = "users"


# パスワードリセットのためのクラス
class PasswordResetToken(Model):
    user = ForeignKeyField(User, backref="reset_tokens")
    token = CharField(unique=True)
    expires_at = DateTimeField(default=lambda: datetime.now() + timedelta(hours=1))

    class Meta:
        database = db
        table_name = "password_reset_tokens"


# プロフィール（ユーザー基本情報）クラス
class Profile(Model):
    user = ForeignKeyField(User, backref="profile", on_delete="CASCADE")
    gender = CharField(null=True)
    birth = DateField(null=True)  # 生年月日
    medical_history = TextField(null=True)  # 既往歴
    allergy = TextField(null=True)  # アレルギー
    municipality = CharField(null=True)  # 市町村

    class Meta:
        database = db
        table_name = "user_basic_information"

    # @property：関数を“属性のように使えるようにする”魔法のデコレータ
    @property
    def age(self):
        # もし誕生日が登録されていなければ None（＝空）を返して終了
        if not self.birth:
            return None
        # 今日の日付を取得してtoday変数に代入
        today = date.today()
        return today.year - self.birth.year - ((today.month, today.day) < (self.birth.month, self.birth.day))


db.create_tables([User, PasswordResetToken, Profile])
