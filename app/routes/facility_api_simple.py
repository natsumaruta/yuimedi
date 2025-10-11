# app/routes/facility_api_simple.py
from pathlib import Path
import sqlite3, math
from flask import Blueprint, request, jsonify

facility_api_simple = Blueprint("facility_api_simple", __name__, url_prefix="/api/simple")

# プロジェクトルート/に mhlw.sqlite がある想定
DB_PATH = (Path(__file__).resolve().parents[1] / "../mhlw.sqlite").resolve()


def get_con():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    to_rad = math.radians
    dlat = to_rad(lat2 - lat1)
    dlon = to_rad(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(to_rad(lat1)) * math.cos(to_rad(lat2)) * math.sin(dlon / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


@facility_api_simple.route("/nearby")
def nearby():
    try:
        lat = float(request.args["lat"])
        lng = float(request.args["lng"])
    except (KeyError, ValueError):
        return jsonify({"error": "lat,lng 必須"}), 400

    radius_km = float(request.args.get("radius_km", 3))
    kind = (request.args.get("kind") or "").strip()

    # 複数診療科対応（例: dept=内科,小児科）
    dept_param = request.args.get("dept", "")
    depts = [d.strip() for d in dept_param.split(",") if d.strip()]

    # ざっくり絞る（高速化）
    dlat = radius_km / 111.0
    dlng = radius_km / (111.0 * max(0.1, math.cos(math.radians(lat))))
    lat_min, lat_max = lat - dlat, lat + dlat
    lng_min, lng_max = lng - dlng, lng + dlng

    with get_con() as con:
        if depts:
            # 診療科あり：dept_hours を JOIN。複数診療科は IN で OR 条件
            placeholders = ",".join(["?"] * len(depts))
            sql = f"""
                SELECT f.id, f.kind, f.name, f.name_kana, f.romaji, f.url, f.addr,
                       f.lat, f.lng, h.dept_name
                FROM facilities f
                JOIN dept_hours h ON h.facility_id = f.id
                WHERE f.lat BETWEEN ? AND ? AND f.lng BETWEEN ? AND ?
                  AND (? = '' OR f.kind = ?)
                  AND h.dept_name IN ({placeholders})
            """
            params = (lat_min, lat_max, lng_min, lng_max, kind, kind, *depts)
        else:
            # 診療科なし：facilities のみ
            sql = """
                SELECT f.id, f.kind, f.name, f.name_kana, f.romaji, f.url, f.addr,
                       f.lat, f.lng, NULL AS dept_name
                FROM facilities f
                WHERE f.lat BETWEEN ? AND ? AND f.lng BETWEEN ? AND ?
                  AND (? = '' OR f.kind = ?)
            """
            params = (lat_min, lat_max, lng_min, lng_max, kind, kind)

        rows = [dict(r) for r in con.execute(sql, params).fetchall()]

    # 厳密距離で半径内だけ返す + URL整形
    out = []
    for r in rows:
        if r["lat"] is None or r["lng"] is None:
            continue

        u = (r.get("url") or "").strip()
        if u and not u.lower().startswith(("http://", "https://")):
            u = "https://" + u.lstrip("/")
        r["url"] = u or None

        dist = haversine_km(lat, lng, float(r["lat"]), float(r["lng"]))
        if dist <= radius_km:
            r["distance_km"] = round(dist, 2)
            out.append(r)

    out.sort(key=lambda x: x["distance_km"])
    return jsonify(out[:200])
