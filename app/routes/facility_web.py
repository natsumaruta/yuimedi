# app/routes/facility_web.py
from flask import Blueprint, render_template, request
from flask_babel import get_locale, _


# 診療科プルダウン用（必要に応じて差し替え）
DEPTS = [
    "内科",
    "小児科",
    "外科",
    "耳鼻咽喉科",
    "眼科",
    "皮膚科",
    "産婦人科",
    "整形外科",
    "精神科",
    "泌尿器科",
    "脳神経外科",
    "循環器内科",
    "消化器内科",
]

facility_web = Blueprint("facility", __name__, url_prefix="/facility")


@facility_web.route("/search")
def search_page():
    # クエリで初期値（例：kind=hospital）を受けてフォーム初期反映
    init = {
        "kind": request.args.get("kind") or "hospital",
        "radius_km": request.args.get("radius_km") or "5",
        "dept": request.args.get("dept") or "",
        "open_now": request.args.get("open_now") or "0",
    }
    return render_template("facility/search.html", DEPTS=DEPTS, init=init, get_locale=get_locale, _=_)
