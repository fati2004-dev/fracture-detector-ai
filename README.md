# 🦴 OsteoScan AI: Fracture Detector

A full-stack web app that detects bone fractures on X-ray images and produces a radiology-style report.

## Features
- **Patient intake form**: name, MRN, age, sex, body region, referring physician, clinical history
- **Drag-and-drop upload** of the radiograph
- **Fracture-only detection**: non-fracture classes ("normal", "healthy", …) and low-confidence boxes are discarded, and overlapping duplicates are merged
- **Better images**: denoising + CLAHE contrast enhancement + sharpening; fracture sites drawn with a translucent fill, corner brackets and numbered labels; zoomed crop of each finding
- **Comparison viewer**: before/after slider, side-by-side view, and the enhanced film
- **Clinical report**: findings, impression, recommendations and priority (routine / priority / urgent), shown on screen and exported as a structured PDF with patient table, images, findings table and sign-off block
- **Google Gemini doctor report**: Gemini looks at the original and annotated X-ray and writes a summary for the treating doctor (patient name, fracture confidence, next step), the anatomical location of each site, **areas requiring attention** (e.g. "upper part of the image: base of 5th metacarpal"), recommendations, suggested imaging and red flags
- **Hugging Face second opinion**: a ViT fracture classifier ([Hemgg/bone-fracture-detection-using-xray](https://huggingface.co/Hemgg/bone-fracture-detection-using-xray)) reads the whole image locally; the report says whether it agrees with the detector
- **Patient studies page**: search, filter, re-open, download or delete past studies

## Documents (français)
- [Présentation PowerPoint](docs/Presentation_OsteoScan_AI.pptx)
- [Rapport de projet](docs/Rapport_OsteoScan_AI.docx)

## Tech stack
- React 19 + Vite + React Router (frontend)
- Flask + OpenCV + ReportLab (backend)
- YOLO model: local `ultralytics` weights **or** the Roboflow hosted model
- Google Gemini for the narrative (OpenAI or a deterministic template as fallbacks)
- Hugging Face `transformers` for the second-opinion classifier

## Setup

### Backend
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env      # then fill in ROBOFLOW_API_KEY, or put weights in backend/weights/best.pt
python app.py             # http://localhost:5000
```

| Variable | Purpose |
|---|---|
| `DETECTOR` | `auto` (default), `yolo` or `roboflow` |
| `YOLO_WEIGHTS` | path to trained weights (needs `pip install ultralytics`) |
| `ROBOFLOW_API_KEY` / `ROBOFLOW_MODEL` | hosted model |
| `CONF_THRESHOLD` | minimum confidence to report a fracture (default 0.40) |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Gemini doctor report (needs billing credit in AI Studio) |
| `HF_TOKEN` / `HF_MODEL` | Hugging Face second-opinion model |
| `OPENAI_API_KEY` | optional fallback LLM |

### Frontend
```bash
cd frontend
npm install
npm run dev               # http://localhost:5173 (proxies /api to :5000)
```

## API
| Method | Path | |
|---|---|---|
| POST | `/api/analyze` | multipart `image` + patient fields → study |
| GET | `/api/studies` | list studies |
| GET / DELETE | `/api/studies/<id>` | one study |
| GET | `/api/studies/<id>/files/<name>` | `original.jpg`, `enhanced.jpg`, `annotated.jpg`, `comparison.jpg`, `finding_N.jpg`, `report.pdf` |
| GET | `/api/health` | engine status |

> ⚠️ Decision-support only. This is not a certified medical device, and every result must be reviewed by a qualified physician.

## 👩‍⚕️ Created by Fatima Ezzahra Kajaj
