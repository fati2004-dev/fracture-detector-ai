"""Fracture Detector AI - Flask API.

POST /api/analyze            multipart: image + patient fields  -> study JSON
GET  /api/studies            list of past studies (newest first)
GET  /api/studies/<id>       one study
DELETE /api/studies/<id>     remove a study
GET  /api/studies/<id>/files/<name>   images and report.pdf
GET  /api/health             engine status
"""
from __future__ import annotations

import json
import os
import re
import shutil
import uuid
from datetime import datetime

import cv2
from flask import Flask, abort, jsonify, request, send_from_directory
from flask_cors import CORS

import config
import imaging
import second_opinion
from ai_report import generate_narrative
from detector import DetectorError, get_detector, postprocess
from report_pdf import build_pdf

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_MB * 1024 * 1024
CORS(app)

STUDY_ID_RE = re.compile(r"^[0-9]{8}-[0-9]{6}-[a-f0-9]{6}$")
FILE_NAME_RE = re.compile(r"^[a-z0-9_]+\.(jpg|pdf)$")
PATIENT_FIELDS = ("name", "patient_id", "age", "sex", "body_part", "physician", "clinical_notes")


def _study_dir(study_id: str):
    if not STUDY_ID_RE.match(study_id):
        abort(404)
    d = config.STUDIES_DIR / study_id
    if not d.is_dir():
        abort(404)
    return d


def _with_urls(study: dict) -> dict:
    base = f"/api/studies/{study['id']}/files"
    study = dict(study)
    study["files"] = {
        "original": f"{base}/original.jpg",
        "enhanced": f"{base}/enhanced.jpg",
        "annotated": f"{base}/annotated.jpg",
        "comparison": f"{base}/comparison.jpg",
        "report": f"{base}/report.pdf",
        "findings": {str(d["id"]): f"{base}/finding_{d['id']}.jpg" for d in study["detections"]},
    }
    return study


@app.get("/")
def home():
    return jsonify({"service": "Fracture Detector AI", "status": "ok"})


@app.get("/api/health")
def health():
    try:
        engine = get_detector().name
        ready = True
    except DetectorError as exc:
        engine, ready = str(exc), False
    return jsonify({
        "ready": ready,
        "engine": engine,
        "llm": "gemini" if config.GEMINI_API_KEY else "openai" if config.OPENAI_API_KEY else None,
        "llm_model": config.GEMINI_MODEL if config.GEMINI_API_KEY else config.OPENAI_MODEL if config.OPENAI_API_KEY else None,
        "second_opinion_model": config.HF_MODEL or None,
        "second_opinion_status": second_opinion.status(),
        "confidence_threshold": config.CONF_THRESHOLD,
    })


@app.post("/api/analyze")
def analyze():
    file = request.files.get("image")
    if not file or not file.filename:
        return jsonify({"error": "Please upload an X-ray image."}), 400
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in config.ALLOWED_EXTENSIONS:
        return jsonify({"error": f"Unsupported file type '.{ext}'."}), 400

    patient = {k: (request.form.get(k) or "").strip()[:500] for k in PATIENT_FIELDS}
    if not patient["name"]:
        return jsonify({"error": "Patient name is required."}), 400

    try:
        original = imaging.normalize_size(imaging.load_image(file.read()))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    try:
        detector = get_detector()
        h, w = original.shape[:2]
        detections = postprocess(detector.predict(original), w, h)
    except DetectorError as exc:
        return jsonify({"error": f"Detection engine unavailable: {exc}"}), 503

    now = datetime.now()
    study_id = f"{now:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
    sdir = config.STUDIES_DIR / study_id
    sdir.mkdir(parents=True)

    enhanced = imaging.enhance_xray(original)
    annotated = imaging.annotate(enhanced, detections)
    cv2.imwrite(str(sdir / "original.jpg"), original, [cv2.IMWRITE_JPEG_QUALITY, 92])
    cv2.imwrite(str(sdir / "enhanced.jpg"), enhanced, [cv2.IMWRITE_JPEG_QUALITY, 92])
    cv2.imwrite(str(sdir / "annotated.jpg"), annotated, [cv2.IMWRITE_JPEG_QUALITY, 92])
    cv2.imwrite(str(sdir / "comparison.jpg"), imaging.side_by_side(original, annotated), [cv2.IMWRITE_JPEG_QUALITY, 90])
    for d in detections:
        cv2.imwrite(str(sdir / f"finding_{d['id']}.jpg"), imaging.crop_finding(annotated, d["box"]))

    second = None
    try:
        second = second_opinion.classify(original)
    except Exception as exc:
        print(f"[second_opinion] failed: {exc}")
    if second:
        second["agrees"] = (second["label"] == "Fractured") == bool(detections)

    images = [cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes() for im in (original, annotated)]
    report, source, note = generate_narrative(patient, detections, second, (w, h), images)
    study = {
        "id": study_id,
        "created": now.isoformat(timespec="seconds"),
        "created_display": now.strftime("%d %b %Y, %H:%M"),
        "original_filename": file.filename,
        "image_size": [w, h],
        "patient": patient,
        "engine": detector.name,
        "fracture_detected": bool(detections),
        "detections": detections,
        "report": report,
        "report_source": source,
        "report_note": note,
        "llm_model": config.GEMINI_MODEL if source == "gemini" else config.OPENAI_MODEL if source == "openai" else None,
        "second_opinion": second,
    }
    build_pdf(study, sdir, sdir / "report.pdf")
    (sdir / "study.json").write_text(json.dumps(study, indent=2), encoding="utf-8")
    return jsonify(_with_urls(study)), 201


@app.get("/api/studies")
def list_studies():
    out = []
    for d in sorted(config.STUDIES_DIR.iterdir(), reverse=True):
        meta = d / "study.json"
        if meta.exists():
            out.append(_with_urls(json.loads(meta.read_text(encoding="utf-8"))))
    return jsonify(out)


@app.get("/api/studies/<study_id>")
def get_study(study_id):
    sdir = _study_dir(study_id)
    return jsonify(_with_urls(json.loads((sdir / "study.json").read_text(encoding="utf-8"))))


@app.delete("/api/studies/<study_id>")
def delete_study(study_id):
    shutil.rmtree(_study_dir(study_id))
    return "", 204


@app.get("/api/studies/<study_id>/files/<name>")
def study_file(study_id, name):
    if not FILE_NAME_RE.match(name):
        abort(404)
    sdir = _study_dir(study_id)
    download = name.endswith(".pdf") and request.args.get("download") == "1"
    dl_name = None
    if download:
        meta = json.loads((sdir / "study.json").read_text(encoding="utf-8"))
        safe = re.sub(r"[^A-Za-z0-9]+", "_", meta["patient"]["name"]).strip("_") or "patient"
        dl_name = f"Fracture_Report_{safe}_{study_id}.pdf"
    return send_from_directory(sdir, name, as_attachment=download, download_name=dl_name)


@app.errorhandler(413)
def too_large(_):
    return jsonify({"error": f"File too large (max {config.MAX_UPLOAD_MB} MB)."}), 413


if __name__ == "__main__":
    # With the debug reloader, only the child process should load the model.
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        second_opinion.preload_in_background()
    # Watch only this project's code: torch/transformers touch files in the
    # Python install, which would otherwise make the reloader restart mid-request.
    import site
    import sys

    ignored = {sys.prefix, sys.base_prefix, site.getusersitepackages(), *site.getsitepackages()}
    app.run(debug=True, port=5000, exclude_patterns=[os.path.join(p, "*") for p in ignored])
