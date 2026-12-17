"""Fracture detection engines.

Every engine returns a list of dicts:
    {"label": str, "confidence": float (0-1), "box": [x1, y1, x2, y2]}
in pixel coordinates of the image that was passed in.
"""
from __future__ import annotations

import os

import cv2
import numpy as np
import requests

import config


class DetectorError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# Engines
# --------------------------------------------------------------------------- #
class YoloDetector:
    name = "YOLO (local weights)"

    def __init__(self, weights: str):
        try:
            from ultralytics import YOLO
        except ImportError as exc:  # pragma: no cover
            raise DetectorError("ultralytics is not installed (pip install ultralytics)") from exc
        self.model = YOLO(weights)

    def predict(self, image_bgr: np.ndarray) -> list[dict]:
        # Run with a low threshold; filtering is done centrally in postprocess().
        result = self.model.predict(image_bgr, conf=0.10, iou=config.IOU_THRESHOLD, verbose=False)[0]
        out = []
        for box in result.boxes:
            x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
            out.append({
                "label": result.names[int(box.cls)],
                "confidence": float(box.conf),
                "box": [x1, y1, x2, y2],
            })
        return out


class RoboflowDetector:
    name = "Roboflow hosted model"

    def __init__(self, api_key: str, model_id: str):
        if not api_key:
            raise DetectorError("ROBOFLOW_API_KEY is not set - add it to backend/.env and save the file")
        self.api_key = api_key
        self.model_id = model_id

    def predict(self, image_bgr: np.ndarray) -> list[dict]:
        ok, buf = cv2.imencode(".jpg", image_bgr, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if not ok:
            raise DetectorError("Could not encode image")
        try:
            resp = requests.post(
                f"https://detect.roboflow.com/{self.model_id}",
                params={"api_key": self.api_key, "confidence": 10, "overlap": int(config.IOU_THRESHOLD * 100)},
                files={"file": ("image.jpg", buf.tobytes(), "image/jpeg")},
                timeout=60,
            )
        except requests.RequestException as exc:
            raise DetectorError(f"Roboflow request failed: {exc}") from exc
        if resp.status_code != 200:
            raise DetectorError(f"Roboflow returned HTTP {resp.status_code}: {resp.text[:200]}")

        out = []
        for p in resp.json().get("predictions", []):
            # Roboflow returns centre x/y + width/height.
            cx, cy, w, h = p["x"], p["y"], p["width"], p["height"]
            out.append({
                "label": p.get("class", "fracture"),
                "confidence": float(p.get("confidence", 0)),
                "box": [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2],
            })
        return out


_engine = None


def get_detector():
    """Build (once) the configured engine."""
    global _engine
    if _engine is not None:
        return _engine

    config.reload_engine_settings()
    choice = config.DETECTOR
    if choice == "yolo" or (choice == "auto" and os.path.exists(config.YOLO_WEIGHTS)):
        _engine = YoloDetector(config.YOLO_WEIGHTS)
    elif choice in ("roboflow", "auto"):
        _engine = RoboflowDetector(config.ROBOFLOW_API_KEY, config.ROBOFLOW_MODEL)
    else:
        raise DetectorError(f"Unknown DETECTOR '{choice}' (use auto, yolo or roboflow)")
    return _engine


# --------------------------------------------------------------------------- #
# Post-processing: keep only real fractures, merge duplicates
# --------------------------------------------------------------------------- #
def is_fracture_label(label: str) -> bool:
    return label.strip().lower().replace("-", " ") not in config.NON_FRACTURE_LABELS


def _iou(a, b) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter == 0:
        return 0.0
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter)


def postprocess(raw: list[dict], width: int, height: int) -> list[dict]:
    """Drop non-fracture classes and low-confidence boxes, clip to the image,
    and apply class-agnostic NMS so one fracture gets one box."""
    candidates = []
    for d in raw:
        if d["confidence"] < config.CONF_THRESHOLD or not is_fracture_label(d["label"]):
            continue
        x1, y1, x2, y2 = d["box"]
        x1, x2 = max(0, min(x1, width - 1)), max(0, min(x2, width - 1))
        y1, y2 = max(0, min(y1, height - 1)), max(0, min(y2, height - 1))
        if (x2 - x1) < 4 or (y2 - y1) < 4:
            continue
        candidates.append({**d, "box": [x1, y1, x2, y2]})

    candidates.sort(key=lambda d: d["confidence"], reverse=True)
    kept: list[dict] = []
    for d in candidates:
        if all(_iou(d["box"], k["box"]) < config.IOU_THRESHOLD for k in kept):
            kept.append(d)

    for i, d in enumerate(kept, 1):
        d["id"] = i
        d["label"] = d["label"].replace("_", " ").replace("-", " ").strip().title()
        d["confidence"] = round(d["confidence"], 4)
        d["box"] = [int(round(v)) for v in d["box"]]
        d["location"] = describe_location(d["box"], width, height)
    return kept


def describe_location(box, width, height) -> str:
    """Rough human-readable position of the box centre within the film."""
    cx = (box[0] + box[2]) / 2 / width
    cy = (box[1] + box[3]) / 2 / height
    vert = "upper" if cy < 1 / 3 else "lower" if cy > 2 / 3 else "middle"
    horiz = "left" if cx < 1 / 3 else "right" if cx > 2 / 3 else "central"
    return f"{vert} {horiz} region of the image"
