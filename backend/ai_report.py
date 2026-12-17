"""Structured radiology-style narrative.

Uses an LLM when OPENAI_API_KEY is set, otherwise a deterministic template.
Both paths return the same dict shape so the PDF and frontend don't care.
"""
from __future__ import annotations

import json

import config

SYSTEM_PROMPT = """You are an assistant that drafts musculoskeletal radiology reports \
from the output of a computer-vision fracture-detection model. You never see the image \
itself, only the model's findings and the clinical context.

Rules:
- Write in the formal, concise style of a radiology report (English).
- Base every statement ONLY on the detections and context provided. Do not invent \
anatomy, laterality, displacement, angulation or measurements that are not given.
- Describe locations only as given (image-relative), e.g. "lower left region of the image".
- Express certainty in proportion to model confidence: >=80% "consistent with", \
60-79% "suggestive of", <60% "possible / equivocal".
- If there are no detections, say no fracture was identified by the model, and note \
that subtle or non-displaced fractures may be missed.
- Recommendations must be standard and conservative (clinical correlation, \
orthopaedic review, immobilisation if indicated, additional views or CT when equivocal).
- Never give a definitive diagnosis; this is a decision-support draft for a physician.

Return ONLY a JSON object with exactly these keys:
{
  "findings": "paragraph describing each detected site",
  "impression": "1-3 numbered short lines",
  "recommendations": ["short action", "..."],
  "urgency": "routine" | "priority" | "urgent"
}"""


def _user_prompt(patient: dict, detections: list[dict]) -> str:
    lines = [
        f"Patient age: {patient.get('age') or 'not provided'}",
        f"Sex: {patient.get('sex') or 'not provided'}",
        f"Body region examined: {patient.get('body_part') or 'not specified'}",
        f"Clinical history / indication: {patient.get('clinical_notes') or 'not provided'}",
        "",
        f"Model detections ({len(detections)}):",
    ]
    if not detections:
        lines.append("- none above the confidence threshold")
    for d in detections:
        lines.append(
            f"- #{d['id']}: class '{d['label']}', confidence {d['confidence'] * 100:.1f}%, "
            f"located in the {d['location']}"
        )
    return "\n".join(lines)


def _confidence_phrase(c: float) -> str:
    if c >= 0.8:
        return "consistent with"
    if c >= 0.6:
        return "suggestive of"
    return "possibly representing"


def _article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def template_report(patient: dict, detections: list[dict]) -> dict:
    region = patient.get("body_part") or "the submitted radiograph"
    if not detections:
        return {
            "findings": (
                f"The AI model analysed {region} and identified no region meeting the "
                f"fracture-detection threshold ({config.CONF_THRESHOLD * 100:.0f}%). "
                "No cortical disruption was flagged."
            ),
            "impression": "1. No radiographic evidence of fracture identified by the AI model.",
            "recommendations": [
                "Correlate with clinical examination and point tenderness.",
                "If clinical suspicion persists, obtain additional views or repeat imaging in 7-10 days.",
            ],
            "urgency": "routine",
        }

    parts = []
    for d in detections:
        parts.append(
            f"Site #{d['id']}: a focal abnormality in the {d['location']} "
            f"{_confidence_phrase(d['confidence'])} {_article(d['label'])} {d['label'].lower()} fracture "
            f"(model confidence {d['confidence'] * 100:.0f}%)."
        )
    top = max(d["confidence"] for d in detections)
    impression = [
        f"{i}. {d['label']} fracture {('suspected' if d['confidence'] < 0.8 else 'likely')} "
        f"- {d['location']}."
        for i, d in enumerate(detections, 1)
    ]
    recs = [
        "Clinical correlation with the site of pain and mechanism of injury.",
        "Orthopaedic review for management planning.",
        "Immobilisation and analgesia as clinically indicated.",
    ]
    if top < 0.7:
        recs.append("Equivocal confidence: consider additional projections or CT for confirmation.")
    return {
        "findings": f"Examination of {region}. " + " ".join(parts),
        "impression": "\n".join(impression),
        "recommendations": recs,
        "urgency": "urgent" if len(detections) > 1 or top >= 0.85 else "priority",
    }


def generate_narrative(patient: dict, detections: list[dict]) -> tuple[dict, str]:
    """Returns (report_dict, source) where source is 'llm' or 'template'."""
    fallback = template_report(patient, detections)
    if not config.OPENAI_API_KEY:
        return fallback, "template"
    try:
        from openai import OpenAI

        client = OpenAI(api_key=config.OPENAI_API_KEY)
        resp = client.chat.completions.create(
            model=config.OPENAI_MODEL,
            temperature=0.2,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _user_prompt(patient, detections)},
            ],
            timeout=45,
        )
        data = json.loads(resp.choices[0].message.content)
        report = {
            "findings": str(data.get("findings") or fallback["findings"]),
            "impression": str(data.get("impression") or fallback["impression"]),
            "recommendations": [str(r) for r in (data.get("recommendations") or fallback["recommendations"])],
            "urgency": data.get("urgency") if data.get("urgency") in ("routine", "priority", "urgent") else fallback["urgency"],
        }
        # Never let the LLM downgrade urgency below what the detections imply.
        order = ["routine", "priority", "urgent"]
        if order.index(report["urgency"]) < order.index(fallback["urgency"]):
            report["urgency"] = fallback["urgency"]
        return report, "llm"
    except Exception as exc:  # network, quota, bad JSON...
        print(f"[ai_report] LLM unavailable, using template: {exc}")
        return fallback, "template"
