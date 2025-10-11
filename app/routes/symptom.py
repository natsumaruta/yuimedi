from flask import Blueprint, render_template, request, redirect, url_for, session, jsonify, current_app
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

    if request.method == "POST":
        # 1) 新UI（hidden JSON優先）
        raw = request.form.get("part_symptom_payload")
        if raw:
            try:
                new_payload = json.loads(raw)
            except json.JSONDecodeError:
                new_payload = None
            if new_payload:
                # かんたんバリデーション
                main_part = new_payload.get("mainPart")
                sub_part = new_payload.get("subPart")
                # mainPart と subPart の整合
                valid_main = main_part in meta.get("parts", {})
                valid_sub = any(sub_part in v for v in meta.get("parts", {}).values())

                # 症状キーは共通＋部位別
                common_vals = {s["value"] for s in meta.get("symptoms_common", [])}
                specific_vals = {s["value"] for s in meta.get("symptoms_by_part", {}).get(sub_part, [])}
                valid_symptoms = all(
                    s in common_vals or s in specific_vals for s in new_payload.get("symptoms", [])
                )

                if not (valid_main and valid_sub and valid_symptoms):
                    # 失敗時は画面に戻す or JSON返却でもOK
                    session["symptom_form_error"] = _("入力内容に不備があります。もう一度お試しください。")
                    return redirect(url_for("symptom.input"))

                # セッション保存（DBは後で）
                session["symptom_form"] = {
                    "mode": "new",
                    "payload": new_payload,
                    "saved_at": datetime.now().isoformat(timespec="seconds"),
                }
                return redirect(url_for("symptom.summary"))

        # 2) 旧UI（後方互換）
        selected = request.form.getlist("symptoms")
        onset = request.form.get("onset") or ""
        temp = request.form.get("temperature") or ""
        note = request.form.get("note") or ""

        session["symptom_form"] = {
            "mode": "legacy",
            "selected": selected,
            "onset": onset,
            "temperature": temp,
            "note": note,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
        }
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
    lang = _cur_lang()

    view = {"mode": data.get("mode"), "saved_at": data.get("saved_at"), "pretty": {}, "raw": data}

    if data.get("mode") == "new":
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
