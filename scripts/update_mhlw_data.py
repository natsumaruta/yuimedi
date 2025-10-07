# scripts/update_mhlw_data.py
from pathlib import Path
import sqlite3
import pandas as pd
from datetime import datetime
from loader import get_latest_sources, read_csv_auto
from settings import Path, DATA_DIR

WEEKDAYS = ["月", "火", "水", "木", "金", "土", "日", "祝"]


def pick_info_columns(df: pd.DataFrame) -> pd.DataFrame:
    # 必要列だけ抽出（列名の揺れにできるだけ強く）
    cols = df.columns

    def col_like(*needles):
        for c in cols:
            if all(n in c for n in needles):
                return c
        return None

    out = pd.DataFrame()
    out["ID"] = df["ID"]
    out["name"] = df[col_like("正式")] or df[col_like("名称")] or ""
    out["addr"] = df[col_like("所在地")] or ""
    tel_col = col_like("電話")
    out["tel"] = df[tel_col] if tel_col else ""
    lat_col = col_like("緯度")
    lng_col = col_like("経度")
    out["lat"] = pd.to_numeric(df[lat_col], errors="coerce") if lat_col else None
    out["lng"] = pd.to_numeric(df[lng_col], errors="coerce") if lng_col else None
    muni_col = col_like("市区町村") or col_like("市町村")
    out["municipality"] = df[muni_col] if muni_col else ""
    url_col = col_like("ホームページ") or col_like("URL")
    out["url"] = df[url_col] if url_col else ""
    return out


def melt_hours(df: pd.DataFrame) -> pd.DataFrame:
    base = df[["ID", "診療科目コード", "診療科目名"]].copy()
    rows = []
    for _, r in base.iterrows():
        for wd in WEEKDAYS:
            row = {
                "facility_id": r["ID"],
                "dept_code": r["診療科目コード"],
                "dept_name": r["診療科目名"],
                "weekday": wd,
                "start": df.get(f"{wd}_診療開始時間", pd.Series([None]))[_],
                "end": df.get(f"{wd}_診療終了時間", pd.Series([None]))[_],
                "r_start": df.get(f"{wd}_外来受付開始時間", pd.Series([None]))[_],
                "r_end": df.get(f"{wd}_外来受付終了時間", pd.Series([None]))[_],
            }
            if any([row["start"], row["end"], row["r_start"], row["r_end"]]):
                rows.append(row)
    return pd.DataFrame(rows)


def upsert(con, df_fac: pd.DataFrame, kind: str, df_hours: pd.DataFrame):
    con.execute(
        """
    CREATE TABLE IF NOT EXISTS facilities (
      id TEXT PRIMARY KEY,
      kind TEXT, name TEXT, addr TEXT, tel TEXT,
      lat REAL, lng REAL, municipality TEXT, url TEXT,
      updated_at TEXT
    )"""
    )
    con.execute(
        """
    CREATE TABLE IF NOT EXISTS dept_hours (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      facility_id TEXT, dept_code TEXT, dept_name TEXT,
      weekday TEXT, start TEXT, end TEXT, r_start TEXT, r_end TEXT
    )"""
    )
    con.execute("CREATE INDEX IF NOT EXISTS idx_fac_kind ON facilities(kind)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_hours_fac ON dept_hours(facility_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_hours_dept ON dept_hours(dept_name)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_hours_week ON dept_hours(weekday)")

    # facilities upsert（簡易：同一ID削除→再insert）
    if not df_fac.empty:
        ids = tuple(df_fac["ID"].unique().tolist())
        if ids:
            qm = ",".join("?" for _ in ids)
            con.execute(f"DELETE FROM facilities WHERE id IN ({qm})", ids)

        df = df_fac.copy()
        df["kind"] = kind
        df["updated_at"] = datetime.now().isoformat(timespec="seconds")
        df.rename(columns={"ID": "id"}, inplace=True)
        df[["id", "kind", "name", "addr", "tel", "lat", "lng", "municipality", "url", "updated_at"]].to_sql(
            "facilities", con, if_exists="append", index=False
        )

    # dept_hours upsert
    if not df_hours.empty:
        ids2 = tuple(df_hours["facility_id"].unique().tolist())
        if ids2:
            qm = ",".join("?" for _ in ids2)
            con.execute(f"DELETE FROM dept_hours WHERE facility_id IN ({qm})", ids2)

        df_hours.to_sql("dept_hours", con, if_exists="append", index=False)


def main():
    src = get_latest_sources()
    con = sqlite3.connect("db.sqlite")
    try:
        # 病院
        if src["hospital"]["info"] and src["hospital"]["hours"]:
            fac = pick_info_columns(read_csv_auto(src["hospital"]["info"]))
            hrs = melt_hours(read_csv_auto(src["hospital"]["hours"]))
            upsert(con, fac, "hospital", hrs)

        # 診療所
        if src["clinic"]["info"] and src["clinic"]["hours"]:
            fac = pick_info_columns(read_csv_auto(src["clinic"]["info"]))
            hrs = melt_hours(read_csv_auto(src["clinic"]["hours"]))
            upsert(con, fac, "clinic", hrs)

        # 歯科（必要なら later）
        # if src["dental"]["info"] and src["dental"]["hours"]: ...

        # 薬局/助産（別テーブルでもOK）
        con.commit()
        print("✅ インポート更新 完了")
    finally:
        con.close()


if __name__ == "__main__":
    main()
