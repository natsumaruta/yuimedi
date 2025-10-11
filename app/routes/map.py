# app.py
from flask import Blueprint, render_template
from app.routes.i18n import get_locale

map_bp = Blueprint("map", __name__, url_prefix="/map")


@map_bp.route("/")
def map_page():
    return render_template("map.html", get_locale=get_locale)
