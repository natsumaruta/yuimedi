# app/routes/facility_api.py
from flask import Blueprint, request, jsonify
from datetime import datetime
from zoneinfo import ZoneInfo  # ← 追加（Py3.9+）
import sqlite3, math

facility_api = Blueprint("facility_api", __name__, url_prefix="/api/facility")

WDMAP = {0: "月", 1: "火", 2: "水", 3: "木", 4: "金", 5: "土", 6: "日"}


def _norm_empty(v: str | None):
    """空文字は None 扱いに正規化（クエリ条件の落とし穴対策）"""
    if v is None:
        return None
    v = v.strip()
    return v if v else None


def open_now_row(row, dt: datetime):
    wd = WDMAP[dt.weekday()]
    start = row.get("start")
    end = row.get("end")
    weekday = row.get("weekday")

    if wd != weekday:
        return False
    if not start or not end:
        return False

    t = dt.strftime("%H:%M")
    end_fix = "23:59" if end == "24:00" else end
    # ※ 夜またぎ(例: 22:00-02:00)は対象外の仕様
    return start <= t <= end_fix


def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    to_rad = math.radians
    dlat = to_rad(lat2 - lat1)
    dlon = to_rad(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(to_rad(lat1)) * math.cos(to_rad(lat2)) * math.sin(dlon / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


# ── 既存: 診療科・種別・いま開いてるか（距離なし）
@facility_api.route("/search")
def search():
    dept = _norm_empty(request.args.get("dept"))
    kind = _norm_empty(request.args.get("kind"))
    now = datetime.now(ZoneInfo("Asia/Tokyo"))  # ← タイムゾーン明示

    with sqlite3.connect("db.sqlite") as con:
        con.row_factory = sqlite3.Row
        cur = con.execute(
            """
            SELECT f.id, f.kind, f.name, f.addr, f.tel, f.lat, f.lng,
                   h.dept_name, h.weekday, h.start, h.end
            FROM facilities f
            JOIN dept_hours h ON f.id = h.facility_id
            WHERE (? IS NULL OR f.kind = ?)
              AND (? IS NULL OR h.dept_name = ?)
            """,
            (kind, kind, dept, dept),
        )
        out = []
        for r in cur.fetchall():
            row = dict(r)
            if open_now_row(row, now):
                out.append(row)
        return jsonify(out)


# ── 新規: 近隣検索 + 任意で診療科/営業中
@facility_api.route("/nearby")
def nearby():
    try:
        lat = float(request.args["lat"])
        lng = float(request.args["lng"])
    except (KeyError, ValueError):
        return jsonify({"error": "lat,lng は必須です"}), 400

    radius_km = float(request.args.get("radius_km", 5))
    kind = _norm_empty(request.args.get("kind"))
    dept = _norm_empty(request.args.get("dept"))
    open_now = request.args.get("open_now") == "1"

    # まずはバウンディングボックスで粗く絞る（高速化）
    dlat = radius_km / 111.0
    dlng = radius_km / (111.0 * max(0.1, math.cos(math.radians(lat))))
    lat_min, lat_max = lat - dlat, lat + dlat
    lng_min, lng_max = lng - dlng, lng + dlng

    with sqlite3.connect("db.sqlite") as con:
        con.row_factory = sqlite3.Row
        cur = con.cursor()

        if dept:
            sql = """
            SELECT f.id, f.kind, f.name, f.addr, f.tel, f.lat, f.lng,
                   h.dept_name, h.weekday, h.start, h.end
            FROM facilities f
            JOIN dept_hours h ON h.facility_id = f.id
            WHERE f.lat BETWEEN ? AND ? AND f.lng BETWEEN ? AND ?
              AND (? IS NULL OR f.kind = ?)
              AND h.dept_name = ?
            """
            params = (lat_min, lat_max, lng_min, lng_max, kind, kind, dept)
        else:
            sql = """
            SELECT f.id, f.kind, f.name, f.addr, f.tel, f.lat, f.lng,
                   NULL AS dept_name, NULL AS weekday, NULL AS start, NULL AS end
            FROM facilities f
            WHERE f.lat BETWEEN ? AND ? AND f.lng BETWEEN ? AND ?
              AND (? IS NULL OR f.kind = ?)
            """
            params = (lat_min, lat_max, lng_min, lng_max, kind, kind)

        rows = [dict(r) for r in cur.execute(sql, params).fetchall()]

    now = datetime.now(ZoneInfo("Asia/Tokyo"))  # ← タイムゾーン明示
    results = []
    for r in rows:
        if r["lat"] is None or r["lng"] is None:
            continue
        dist = haversine_km(lat, lng, float(r["lat"]), float(r["lng"]))
        if dist > radius_km:
            continue
        if open_now and dept:
            if not open_now_row(r, now):
                continue
        r["distance_km"] = round(dist, 2)
        results.append(r)

    results.sort(key=lambda x: x["distance_km"])
    return jsonify(results[:100])  # 念のため上位100件まで
