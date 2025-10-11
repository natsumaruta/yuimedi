# app.py
from flask import Blueprint, render_template

map_bp = Blueprint("map", __name__, url_prefix="/map")


@map_bp.route("/")
def map_page():
    return render_template("map.html")
