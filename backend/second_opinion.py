"""Second-opinion fracture classifier from Hugging Face, run locally.

Default model: Hemgg/bone-fracture-detection-using-xray (ViT-Base,
labels 'fractured' / 'not fractured'). It classifies the WHOLE image, so it
complements the box detector: if both agree, confidence in the result is higher;
if they disagree, the report flags it for careful review.
"""
from __future__ import annotations

import os
import threading

# The xet transfer backend stalls on slow/unstable connections; plain HTTP resumes.
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

import cv2
import numpy as np

import config

_lock = threading.Lock()
_pipe = None
_status = "not loaded"


def status() -> str:
    return _status


def _load():
    global _pipe, _status
    with _lock:
        if _pipe is not None or not config.HF_MODEL:
            return _pipe
        try:
            from transformers import pipeline

            _pipe = pipeline("image-classification", model=config.HF_MODEL, token=config.HF_TOKEN or None)
            _status = "ready"
        except Exception as exc:  # missing transformers/torch, no network, bad token...
            _status = f"unavailable: {exc.__class__.__name__}: {str(exc)[:160]}"
            print(f"[second_opinion] {_status}")
        return _pipe


def preload_in_background() -> None:
    """Load the model at startup without blocking the server."""
    global _status
    if config.HF_MODEL and _status == "not loaded":
        _status = "loading"
        threading.Thread(target=_load, daemon=True).start()


def classify(image_bgr: np.ndarray) -> dict | None:
    """Never blocks on the (possibly long) first download: returns None until ready."""
    pipe = _pipe
    if pipe is None:
        if _status == "not loaded":
            preload_in_background()
        return None
    from PIL import Image

    rgb = Image.fromarray(cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB))
    scores = {r["label"].strip().lower(): float(r["score"]) for r in pipe(rgb, top_k=None)}
    p_frac = next((v for k, v in scores.items() if k.startswith("fractur")), None)
    if p_frac is None:  # unknown label scheme: take 1 - P(normal)
        p_frac = 1.0 - next((v for k, v in scores.items() if "not" in k or "normal" in k), 0.0)
    return {
        "model": config.HF_MODEL,
        "fracture_probability": round(p_frac, 4),
        "label": "Fractured" if p_frac >= 0.5 else "Not fractured",
    }
