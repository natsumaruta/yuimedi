from flask_login import UserMixin
from peewee import SqliteDatabase, Model, IntegerField, CharField, TextField, DateTimeField, ForeignKeyField

# Python標準の日時クラス
from datetime import datetime, timedelta

db = SqliteDatabase("db.sqlite")


class User(UserMixin, Model):
    id = IntegerField(primary_key=True)
    name = CharField(unique=True)
    email = CharField(unique=True)
    password = TextField()
    created_at = DateTimeField(default=datetime.now)
    updated_at = DateTimeField(default=datetime.now)

    class Meta:
        database = db
        table_name = "users"


class PasswordResetToken(Model):
    user = ForeignKeyField(User, backref="reset_tokens")
    token = CharField(unique=True)
    expires_at = DateTimeField(default=lambda: datetime.now() + timedelta(hours=1))

    class Meta:
        database = db
        table_name = "password_reset_tokens"


db.create_tables([User, PasswordResetToken])
