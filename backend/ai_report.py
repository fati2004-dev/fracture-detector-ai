"""Doctor-facing narrative: findings, attention areas and recommendations.

Order of providers:
  1. Gemini (multimodal: sees the original + annotated X-ray)
  2. OpenAI (text only, if OPENAI_API_KEY is set)
  3. Deterministic template (always works)
All return the same dict shape (see REPORT_KEYS) so the PDF and UI don't care.
"""
from __future__ import annotations

import base64
import json

import requests

import config

URGENCIES = ("routine", "priority", "urgent")

SYSTEM_PROMPT = """You are a senior musculoskeletal radiologist assisting a treating physician. \
You receive (1) the original X-ray, (2) the same X-ray with AI-detected fracture sites boxed \
in red and numbered (#1, #2...), (3) the detector's output, (4) a second-opinion whole-image \
classifier result and (5) the patient's details.

Write a concise, clinically useful report addressed to the treating doctor.

How to reason:
- Look at the images yourself. Identify the body part / bones shown and, for each numbered \
box, the most likely bone and segment (e.g. "distal radius metaphysis", "4th metacarpal shaft", \
"proximal phalanx of the middle finger"). If you cannot tell confidently, say "uncertain" rather than guess.
- Describe what you see at each site: fracture line orientation (transverse, oblique, spiral, \
comminuted), visible displacement/angulation, joint involvement - ONLY if visible. Never invent measurements.
- Also look OUTSIDE the boxes: point out any other region that deserves the doctor's attention \
(e.g. "upper part of the image: possible cortical irregularity at the base of the 5th metacarpal", \
"joint space at the wrist"). This is what attention_areas is for.
- Weigh the evidence: detector confidence >=80% "consistent with", 60-79% "suggestive of", \
<60% "possible/equivocal". If the second-opinion classifier disagrees with the detector, say so \
explicitly and lower your certainty.
- If no fracture is detected, say so, but mention the regions where an occult or subtle fracture \
could hide for this body part, and whether follow-up imaging is advisable.

Recommendations must be concrete, standard-of-care actions for the doctor (e.g. "Assess \
neurovascular status of the hand", "Obtain dedicated scaphoid views", "Splint in position of \
function and refer to orthopaedics within 24-48 h", "CT if articular involvement is suspected"). \
Tailor them to the patient's age, sex and clinical history when given.

Never present the result as a definitive diagnosis - this is decision support.
Write in English. Return ONLY JSON matching the schema."""

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "STRING", "description": "2-3 sentences for the doctor: patient name, what was found, overall confidence, the most important next step."},
        "body_part_identified": {"type": "STRING", "description": "Body part/bones visible in the image, or 'uncertain'."},
        "findings": {"type": "STRING", "description": "Paragraph describing each numbered site (bone, segment, pattern, confidence)."},
        "sites": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "id": {"type": "INTEGER"},
                    "anatomical_location": {"type": "STRING"},
                    "description": {"type": "STRING"},
                },
                "required": ["id", "anatomical_location", "description"],
            },
        },
        "attention_areas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "area": {"type": "STRING", "description": "e.g. 'Upper part of the image - base of the 5th metacarpal'"},
                    "reason": {"type": "STRING"},
                },
                "required": ["area", "reason"],
            },
        },
        "impression": {"type": "STRING", "description": "1-3 numbered lines."},
        "recommendations": {"type": "ARRAY", "items": {"type": "STRING"}},
        "suggested_imaging": {"type": "ARRAY", "items": {"type": "STRING"}},
        "red_flags": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "Clinical signs the doctor must check (neurovascular, open fracture, compartment syndrome...)."},
        "urgency": {"type": "STRING", "enum": list(URGENCIES)},
    },
    "required": ["summary", "findings", "attention_areas", "impression", "recommendations", "urgency"],
}


# --------------------------------------------------------------------------- #
# Prompt context
# --------------------------------------------------------------------------- #
def _context(patient: dict, detections: list[dict], second: dict | None, image_size) -> str:
    w, h = image_size
    lines = [
        "PATIENT",
        f"- Name: {patient.get('name') or 'not provided'}",
        f"- Age: {patient.get('age') or 'not provided'}   Sex: {patient.get('sex') or 'not provided'}",
        f"- Body region (as entered): {patient.get('body_part') or 'not specified'}",
        f"- Clinical history: {patient.get('clinical_notes') or 'not provided'}",
        "",
        f"DETECTOR (object detection, threshold {config.CONF_THRESHOLD * 100:.0f}%): {len(detections)} site(s)",
    ]
    for d in detections:
        x1, y1, x2, y2 = d["box"]
        lines.append(
            f"- #{d['id']}: '{d['label']}' {d['confidence'] * 100:.1f}% - {d['location']} "
            f"(box x {x1 / w:.2f}-{x2 / w:.2f}, y {y1 / h:.2f}-{y2 / h:.2f} as fraction of width/height)"
        )
    if not detections:
        lines.append("- none above threshold")
    lines.append("")
    if second:
        lines.append(
            f"SECOND OPINION ({second['model']}, whole-image classifier): {second['label']} "
            f"- fracture probability {second['fracture_probability'] * 100:.1f}%"
        )
    else:
        lines.append("SECOND OPINION: not available")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Providers
# --------------------------------------------------------------------------- #
def _gemini(context: str, images: list[bytes]) -> dict:
    parts = []
    for label, data in zip(("Image 1 - original X-ray:", "Image 2 - AI-annotated X-ray (red numbered boxes = detected sites):"), images):
        parts += [{"text": label}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(data).decode()}}]
    parts.append({"text": context})
    resp = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent",
        headers={"x-goog-api-key": config.GEMINI_API_KEY},
        json={
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
                "responseSchema": RESPONSE_SCHEMA,
            },
        },
        timeout=90,
    )
    if resp.status_code != 200:
        try:
            msg = resp.json()["error"]["message"]
        except Exception:
            msg = resp.text
        raise RuntimeError(f"Gemini HTTP {resp.status_code}: {msg[:180]}")
    text = "".join(p.get("text", "") for p in resp.json()["candidates"][0]["content"]["parts"])
    return json.loads(text)


def _openai(context: str) -> dict:
    from openai import OpenAI

    client = OpenAI(api_key=config.OPENAI_API_KEY)
    resp = client.chat.completions.create(
        model=config.OPENAI_MODEL,
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT + "\n\nYou cannot see the images in this mode; rely on the text only. JSON keys: "
             + ", ".join(RESPONSE_SCHEMA["properties"].keys())},
            {"role": "user", "content": context},
        ],
        timeout=45,
    )
    return json.loads(resp.choices[0].message.content)


# --------------------------------------------------------------------------- #
# Template (no API needed)
# --------------------------------------------------------------------------- #
def _fx(label: str) -> str:
    """'Oblique' -> 'oblique fracture'; 'Fractured' -> 'fracture'."""
    l = label.strip().lower()
    return "fracture" if l.startswith("fractur") else f"{l} fracture"


def _article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def _confidence_phrase(c: float) -> str:
    return "consistent with" if c >= 0.8 else "suggestive of" if c >= 0.6 else "possibly representing"


def template_report(patient: dict, detections: list[dict], second: dict | None) -> dict:
    name = patient.get("name") or "The patient"
    region = patient.get("body_part") or "the submitted radiograph"
    disagree = second and (second["label"] == "Fractured") != bool(detections)
    second_txt = (
        f" The second-opinion classifier estimates a {second['fracture_probability'] * 100:.0f}% fracture probability"
        f"{' and DISAGREES with the detector' if disagree else ', in agreement with the detector'}."
        if second else ""
    )

    if not detections:
        attention = [{"area": "Cortical margins of all visible bones", "reason": "Subtle or non-displaced fractures may be below the detection threshold."}]
        if disagree:
            attention.insert(0, {"area": "Whole image", "reason": "The second-opinion model suggests a fracture although no site was localised - review carefully."})
        return {
            "summary": f"{name}: no fracture was localised by the AI on {region}.{second_txt} Correlate clinically.",
            "body_part_identified": patient.get("body_part") or "uncertain",
            "findings": f"No region on {region} met the {config.CONF_THRESHOLD * 100:.0f}% fracture-detection threshold.{second_txt}",
            "sites": [],
            "attention_areas": attention,
            "impression": "1. No radiographic evidence of fracture identified by the AI model.",
            "recommendations": [
                "Correlate with clinical examination and point tenderness.",
                "If clinical suspicion persists, immobilise and repeat imaging in 7-10 days.",
            ],
            "suggested_imaging": ["Additional projections (oblique / lateral) if pain is focal."] + (["Consider CT or MRI given model disagreement."] if disagree else []),
            "red_flags": ["Focal bony tenderness despite a negative film", "Inability to bear weight or use the limb"],
            "urgency": "priority" if disagree else "routine",
        }

    sites, attention, parts = [], [], []
    for d in detections:
        parts.append(
            f"Site #{d['id']}: focal abnormality in the {d['location']} {_confidence_phrase(d['confidence'])} "
            f"{_article(_fx(d['label']))} {_fx(d['label'])} (confidence {d['confidence'] * 100:.0f}%)."
        )
        sites.append({"id": d["id"], "anatomical_location": d["location"], "description": f"{_fx(d['label']).capitalize()}, {d['confidence'] * 100:.0f}% confidence"})
        attention.append({"area": d["location"].capitalize(), "reason": f"Detected site #{d['id']} - check alignment, displacement and joint involvement."})
    top = max(d["confidence"] for d in detections)
    recs = [
        "Assess neurovascular status distal to the injury.",
        "Immobilise the affected segment and provide analgesia.",
        "Orthopaedic review for management planning.",
        "Clinical correlation with the site of pain and mechanism of injury.",
    ]
    imaging = ["Orthogonal (AP + lateral) views if not already obtained."]
    if top < 0.7 or disagree:
        imaging.append("CT to confirm the fracture and assess extent (equivocal AI confidence).")
    return {
        "summary": (f"{name}: {len(detections)} suspected fracture site(s) on {region}, highest confidence "
                    f"{top * 100:.0f}%.{second_txt} Recommend immobilisation and orthopaedic review."),
        "body_part_identified": patient.get("body_part") or "uncertain",
        "findings": f"Examination of {region}. " + " ".join(parts) + second_txt,
        "sites": sites,
        "attention_areas": attention,
        "impression": "\n".join(
            f"{i}. {_fx(d['label']).capitalize()} {'likely' if d['confidence'] >= 0.8 else 'suspected'} - {d['location']}."
            for i, d in enumerate(detections, 1)
        ),
        "recommendations": recs,
        "suggested_imaging": imaging,
        "red_flags": ["Open wound over the fracture site", "Neurovascular compromise", "Severe swelling / compartment syndrome signs"],
        "urgency": "urgent" if len(detections) > 1 or top >= 0.85 else "priority",
    }


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def _normalise(data: dict, fallback: dict) -> dict:
    def lst(key):
        v = data.get(key)
        return [x for x in v if x] if isinstance(v, list) and v else fallback.get(key, [])

    out = {
        "summary": str(data.get("summary") or fallback["summary"]),
        "body_part_identified": str(data.get("body_part_identified") or fallback["body_part_identified"]),
        "findings": str(data.get("findings") or fallback["findings"]),
        "sites": lst("sites"),
        "attention_areas": [a for a in lst("attention_areas") if isinstance(a, dict) and a.get("area")],
        "impression": str(data.get("impression") or fallback["impression"]),
        "recommendations": [str(r) for r in lst("recommendations")],
        "suggested_imaging": [str(r) for r in lst("suggested_imaging")],
        "red_flags": [str(r) for r in lst("red_flags")],
        "urgency": data.get("urgency") if data.get("urgency") in URGENCIES else fallback["urgency"],
    }
    # The LLM may raise urgency, never lower it below what the detections imply.
    if URGENCIES.index(out["urgency"]) < URGENCIES.index(fallback["urgency"]):
        out["urgency"] = fallback["urgency"]
    return out


def generate_narrative(patient, detections, second, image_size, images: list[bytes]) -> tuple[dict, str, str | None]:
    """Returns (report, source, note). source: 'gemini' | 'openai' | 'template'.
    note explains why an LLM was skipped (shown to the user), or None."""
    fallback = template_report(patient, detections, second)
    context = _context(patient, detections, second, image_size)
    notes = []

    if config.GEMINI_API_KEY:
        try:
            return _normalise(_gemini(context, images), fallback), "gemini", None
        except Exception as exc:
            print(f"[ai_report] Gemini failed: {exc}")
            notes.append(str(exc))
    if config.OPENAI_API_KEY:
        try:
            return _normalise(_openai(context), fallback), "openai", None
        except Exception as exc:
            print(f"[ai_report] OpenAI failed: {exc}")
            notes.append(f"OpenAI: {exc}"[:200])
    return fallback, "template", ("; ".join(notes) or None)
