"""Image pre-processing and clinical-style annotation."""
from __future__ import annotations

import cv2
import numpy as np

# BGR colours
RED = (60, 60, 235)
WHITE = (255, 255, 255)
TEAL = (170, 150, 0)
DARK = (25, 25, 25)


def load_image(data: bytes) -> np.ndarray:
    arr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("The uploaded file is not a readable image")
    return img


def normalize_size(img: np.ndarray, max_side: int = 1600) -> np.ndarray:
    h, w = img.shape[:2]
    scale = max_side / max(h, w)
    if scale < 1:
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def enhance_xray(img: np.ndarray) -> np.ndarray:
    """Radiograph enhancement: grayscale, light denoise, CLAHE contrast and
    mild unsharp masking so cortical lines are easier to read."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    gray = cv2.fastNlMeansDenoising(gray, None, h=5, templateWindowSize=7, searchWindowSize=21)
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    eq = clahe.apply(gray)
    blur = cv2.GaussianBlur(eq, (0, 0), sigmaX=2.0)
    sharp = cv2.addWeighted(eq, 1.5, blur, -0.5, 0)
    return cv2.cvtColor(sharp, cv2.COLOR_GRAY2BGR)


def _scale(img) -> float:
    return max(img.shape[:2]) / 1000.0


def _label(img, text, x, y, color):
    s = _scale(img)
    font, fs, th = cv2.FONT_HERSHEY_SIMPLEX, 0.55 * s + 0.15, max(1, int(round(1.4 * s)))
    (tw, tht), base = cv2.getTextSize(text, font, fs, th)
    pad = int(6 * s) + 2
    y_top = y - tht - 2 * pad
    if y_top < 0:  # no room above the box -> draw inside it
        y_top = y
    cv2.rectangle(img, (x, y_top), (x + tw + 2 * pad, y_top + tht + 2 * pad), color, -1, cv2.LINE_AA)
    cv2.putText(img, text, (x + pad, y_top + tht + pad - 1), font, fs, WHITE, th, cv2.LINE_AA)


def annotate(base: np.ndarray, detections: list[dict]) -> np.ndarray:
    """Draw ONLY the fracture findings: translucent fill, outline, corner
    brackets and a numbered label. With no findings the image is returned
    unchanged apart from a small 'no fracture detected' banner."""
    img = base.copy()
    s = _scale(img)
    thick = max(2, int(round(2.5 * s)))

    if not detections:
        _banner(img, "No fracture detected", TEAL)
        return img

    overlay = img.copy()
    for d in detections:
        x1, y1, x2, y2 = d["box"]
        cv2.rectangle(overlay, (x1, y1), (x2, y2), RED, -1)
    img = cv2.addWeighted(overlay, 0.15, img, 0.85, 0)

    for d in detections:
        x1, y1, x2, y2 = d["box"]
        cv2.rectangle(img, (x1, y1), (x2, y2), RED, thick, cv2.LINE_AA)
        L = int(min(x2 - x1, y2 - y1) * 0.25)
        for (cx, cy, dx, dy) in ((x1, y1, 1, 1), (x2, y1, -1, 1), (x1, y2, 1, -1), (x2, y2, -1, -1)):
            cv2.line(img, (cx, cy), (cx + dx * L, cy), WHITE, thick, cv2.LINE_AA)
            cv2.line(img, (cx, cy), (cx, cy + dy * L), WHITE, thick, cv2.LINE_AA)
        _label(img, f"#{d['id']} {d['label']} {d['confidence'] * 100:.0f}%", x1, y1, RED)

    _banner(img, f"{len(detections)} suspected fracture site(s)", RED)
    return img


def _banner(img, text, color):
    s = _scale(img)
    font, fs, th = cv2.FONT_HERSHEY_SIMPLEX, 0.6 * s + 0.2, max(1, int(round(1.5 * s)))
    (tw, tht), _ = cv2.getTextSize(text, font, fs, th)
    pad = int(10 * s) + 4
    cv2.rectangle(img, (0, 0), (tw + 2 * pad, tht + 2 * pad), color, -1)
    cv2.putText(img, text, (pad, tht + pad), font, fs, WHITE, th, cv2.LINE_AA)


def side_by_side(left: np.ndarray, right: np.ndarray, titles=("ORIGINAL", "AI ANALYSIS")) -> np.ndarray:
    h = max(left.shape[0], right.shape[0])

    def fit(im):
        scale = h / im.shape[0]
        return cv2.resize(im, (int(im.shape[1] * scale), h))

    left, right = fit(left), fit(right)
    bar = int(h * 0.06) + 10
    gap = 12
    canvas = np.full((h + bar, left.shape[1] + right.shape[1] + gap, 3), DARK, np.uint8)
    canvas[bar:, : left.shape[1]] = left
    canvas[bar:, left.shape[1] + gap:] = right
    font, fs = cv2.FONT_HERSHEY_SIMPLEX, bar / 45
    th = max(1, int(bar / 22))
    cv2.putText(canvas, titles[0], (14, int(bar * 0.7)), font, fs, WHITE, th, cv2.LINE_AA)
    cv2.putText(canvas, titles[1], (left.shape[1] + gap + 14, int(bar * 0.7)), font, fs, WHITE, th, cv2.LINE_AA)
    return canvas


def crop_finding(img: np.ndarray, box, margin: float = 0.35, size: int = 360) -> np.ndarray:
    """Zoomed crop around a finding, for the report's detail panel."""
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    mx, my = int(w * margin) + 10, int(h * margin) + 10
    H, W = img.shape[:2]
    crop = img[max(0, y1 - my): min(H, y2 + my), max(0, x1 - mx): min(W, x2 + mx)]
    scale = size / max(crop.shape[:2])
    return cv2.resize(crop, (int(crop.shape[1] * scale), int(crop.shape[0] * scale)), interpolation=cv2.INTER_CUBIC)
