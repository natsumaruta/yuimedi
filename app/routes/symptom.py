from flask import Blueprint, render_template, request, redirect, url_for, session, current_app
from flask_login import login_required, current_user
from datetime import datetime
from flask_babel import get_locale, _, lazy_gettext as _l
from pathlib import Path
import json

# Blueprint
symptom_bp = Blueprint("symptom", __name__, url_prefix="/symptom")

# --- 既存の“簡易プリセット”は後方互換のため残す（旧UIで使用時のラベル解決用） ---
SYMPTOMS = [
    ("fever", _l("発熱")),
    ("cough", _l("せき")),
    ("sore_throat", _l("のどの痛み")),
    ("runny_nose", _l("鼻水")),
    ("headache", _l("頭痛")),
    ("nausea", _l("吐き気")),
    ("vomit", _l("嘔吐")),
    ("diarrhea", _l("下痢")),
    ("fatigue", _l("だるさ")),
    ("chest_pain", _l("胸の痛み")),
]

# symptom.py に追記（定義部のどこかに）
RECOMMEND_RULES = {
    "fever": ["内科"],
    "cough": ["内科", "呼吸器内科"],
    "abdominal_pain": ["内科", "消化器内科"],
    "headache": ["内科", "脳神経外科"],  # ご要望通り
    "nausea": ["内科", "消化器内科"],
    "runny_nose": ["内科"],
    "sore_throat": ["内科"],  # 必要なら "耳鼻咽喉科" を追加してもOK
    "fatigue": ["内科"],
    "other": [],
}


# ===== JSONマスタの読込 =====
def _load_meta():
    """
    app/data/symptom_meta.json を読む。
    構造（例）:
      {
        "parts": { "head_face": ["throat", ...], ... },
        "labels": { "throat": {"ja":"喉","en":"Throat",...}, ... },
        "symptoms_common": [ {"value":"pain","i18n":{"ja":"痛い",...}}, ... ],
        "symptoms_by_part": { "throat":[{"value":"sore_throat","i18n":{...}}, ...], ... }
      }
    """
    meta_path = Path(current_app.root_path) / "static" / "locales" / "symptom_meta.json"
    with meta_path.open(encoding="utf-8") as f:
        return json.load(f)


def _cur_lang():
    # 'ja_JP' → 'ja' のように2文字優先
    return str(get_locale())[:2] or "ja"


def _label_from_key(meta, key, default=None):
    """labels セクションから現在言語で表示用ラベルを取得"""
    lang = _cur_lang()
    lbl = meta.get("labels", {}).get(key) or {}
    return lbl.get(lang) or lbl.get("ja") or default or key


def _symptom_label(i18n_obj):
    """symptoms_* の i18n から現在言語のラベルを取得"""
    lang = _cur_lang()
    if not isinstance(i18n_obj, dict):
        return str(i18n_obj)
    return i18n_obj.get(lang) or i18n_obj.get("ja") or ""


# ===== 画面 =====


# 症状入力（新UI/旧UIどちらでも受ける）
@symptom_bp.route("/input", methods=["GET", "POST"], endpoint="input")
@login_required
def input_symptom():
    """
    - GET: 画面表示。JSONマスタをテンプレに埋め込む（|tojson）
    - POST:
        新UI: hidden 'part_symptom_payload' にJSONで一括
        旧UI: checkbox 'symptoms' + onset/temperature/note
    """
    meta = _load_meta()
    lang = _cur_lang()

    def _recommend_departments(selected_symptoms):
        rec = []
        for s in selected_symptoms or []:
            rec.extend(RECOMMEND_RULES.get(s, []))
        # 重複除去・順序安定化
        seen = set()
        uniq = []
        for x in rec:
            if x not in seen:
                uniq.append(x)
                seen.add(x)
        return uniq

    if request.method == "POST":
        # 新しい詳細症状入力フォームの処理
        selected_symptoms = request.form.getlist("symptoms")
        temperature = request.form.get("temperature") or ""
        respiratory_symptoms = request.form.getlist("respiratory_symptoms")
        abdominal_location = request.form.getlist("abdominal_location")
        bowel_movement = request.form.getlist("bowel_movement")
        stool_color = request.form.get("stool_color") or ""
        headache_location = request.form.get("headache_location") or ""
        headache_other = request.form.getlist("headache_other")
        symptom_timing = request.form.getlist("symptom_timing")
        severity = request.form.get("severity") or ""
        symptom_start = request.form.get("symptom_start") or ""
        current_medications = request.form.get("current_medications") or ""
        medication_book = request.form.get("medication_book") or ""
        additional_notes = request.form.get("additional_notes") or ""

        # 受診科の目安を作る
        recommended_depts = _recommend_departments(selected_symptoms)

        # セッション保存
        session["symptom_form"] = {
            "mode": "detailed",
            "selected_symptoms": selected_symptoms,
            "temperature": temperature,
            "respiratory_symptoms": respiratory_symptoms,
            "abdominal_location": abdominal_location,
            "bowel_movement": bowel_movement,
            "stool_color": stool_color,
            "headache_location": headache_location,
            "headache_other": headache_other,
            "symptom_timing": symptom_timing,
            "severity": severity,
            "symptom_start": symptom_start,
            "current_medications": current_medications,
            "medication_book": medication_book,
            "additional_notes": additional_notes,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
        }

        # ★ 推奨診療科を別キーでも保存
        session["recommended_depts"] = recommended_depts

        return redirect(url_for("symptom.summary"))

    # GET
    return render_template(
        "symptom/input.html",
        get_locale=get_locale,
        _=_,
        META=meta,  # JSONマスタ → Jinjaで |tojson してJSへ
        CURRENT_LANG=lang,
    )


# 症状まとめ（医療者向けプレビュー）
@symptom_bp.route("/summary", methods=["GET"], endpoint="summary")
@login_required
def symptom_summary():
    data = session.get("symptom_form") or {}
    meta = _load_meta()

    view = {"mode": data.get("mode"), "saved_at": data.get("saved_at"), "pretty": {}, "raw": data}

    if data.get("mode") == "detailed":
        # 新しい詳細症状フォームの処理
        symptom_labels = {
            "fever": _("発熱"),
            "cough": _("咳"),
            "abdominal_pain": _("腹痛"),
            "headache": _("頭痛"),
            "nausea": _("吐き気"),
            "sore_throat": _("喉の痛み"),
            "fatigue": _("体のだるさ"),
            "other": _("その他"),
        }

        respiratory_labels = {
            "shortness_of_breath": _("息苦しい"),
            "white_sputum": _("白い痰が出る"),
            "yellow_sputum": _("黄色い痰が出る"),
            "thick_sputum": _("粘調な痰"),
            "thin_sputum": _("さらさらな痰"),
            "bloody_sputum": _("血痰"),
            "no_sputum": _("痰は出ない"),
        }

        abdominal_location_labels = {
            "upper_abdomen": _("上腹部"),
            "lower_abdomen": _("下腹部"),
            "right_side": _("右脇腹"),
            "left_side": _("左脇腹"),
        }

        bowel_movement_labels = {
            "normal": _("普通"),
            "constipation": _("便秘"),
            "soft_stool": _("軟便"),
            "bloody_stool": _("血便"),
            "watery_stool": _("水様便"),
        }

        stool_color_labels = {"brown": _("茶色"), "gray": _("灰白色"), "black": _("黒色")}

        headache_location_labels = {
            "front": _("頭の前"),
            "back": _("頭の後ろ"),
            "top": _("頭頂"),
            "right_side": _("右側頭部"),
            "left_side": _("左側頭部"),
        }

        headache_other_labels = {
            "head_heaviness": _("頭重感"),
            "dizziness": _("めまい"),
            "numbness": _("しびれ"),
            "tinnitus": _("耳鳴り"),
            "hearing_loss": _("難聴"),
            "speech_difficulty": _("言葉が出にくい"),
            "slurred_speech": _("呂律が回らない"),
        }

        timing_labels = {
            "morning": _("朝"),
            "afternoon": _("昼"),
            "evening": _("夕"),
            "during_sleep": _("就寝中"),
            "upon_waking": _("起床時"),
            "irregular": _("不定期"),
        }

        view["pretty"] = {
            "selected_symptoms": [symptom_labels.get(s, s) for s in data.get("selected_symptoms", [])],
            "temperature": data.get("temperature"),
            "respiratory_symptoms": [
                respiratory_labels.get(s, s) for s in data.get("respiratory_symptoms", [])
            ],
            "abdominal_location": [
                abdominal_location_labels.get(s, s) for s in data.get("abdominal_location", [])
            ],
            "bowel_movement": [bowel_movement_labels.get(s, s) for s in data.get("bowel_movement", [])],
            "stool_color": stool_color_labels.get(data.get("stool_color"), data.get("stool_color")),
            "headache_location": headache_location_labels.get(
                data.get("headache_location"), data.get("headache_location")
            ),
            "headache_other": [headache_other_labels.get(s, s) for s in data.get("headache_other", [])],
            "symptom_timing": [timing_labels.get(s, s) for s in data.get("symptom_timing", [])],
            "severity": data.get("severity"),
            "symptom_start": data.get("symptom_start"),
            "current_medications": data.get("current_medications"),
            "medication_book": data.get("medication_book"),
            "additional_notes": data.get("additional_notes"),
        }

    elif data.get("mode") == "new":
        p = data.get("payload", {}) or {}
        main_part = p.get("mainPart")
        sub_part = p.get("subPart")
        symptoms = p.get("symptoms", [])
        note = p.get("note", "")
        onset = p.get("onset", "")
        course = p.get("course")  # 追加するなら
        severity = p.get("severity")

        # 表示ラベル化
        main_label = _label_from_key(meta, main_part, default=main_part)
        sub_label = _label_from_key(meta, sub_part, default=sub_part)

        # 症状ラベル
        common_map = {s["value"]: _symptom_label(s["i18n"]) for s in meta.get("symptoms_common", [])}
        spec_map = {
            s["value"]: _symptom_label(s["i18n"]) for s in meta.get("symptoms_by_part", {}).get(sub_part, [])
        }
        symptom_labels = [common_map.get(x) or spec_map.get(x) or x for x in symptoms]

        view["pretty"] = {
            "main_part": main_label,
            "sub_part": sub_label,
            "symptoms": symptom_labels,
            "note": note,
            "onset": onset,
            "course": course,
            "severity": severity,
        }

    else:
        # legacy
        key_to_label = {k: str(v) for k, v in SYMPTOMS}
        labels = [key_to_label.get(k, k) for k in data.get("selected", [])]
        view["pretty"] = {
            "symptoms": labels,
            "onset": data.get("onset"),
            "temperature": data.get("temperature"),
            "note": data.get("note"),
        }

    return render_template(
        "symptom/summary.html",
        view=view,
        user=current_user,
        get_locale=get_locale,
        _=_,
        data=data,  # data変数を追加
    )


# 夜間・救急受診
@symptom_bp.route("/emergency", methods=["GET"], endpoint="emergency")
@login_required
def emergency():
    return render_template("symptom/emergency.html", get_locale=get_locale, _=_)
