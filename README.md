# 🦴 OsteoScan AI: Fracture Detector

A full-stack web app that detects bone fractures on X-ray images and produces a radiology-style report.

## Features
- **Patient intake form**: name, MRN, age, sex, body region, referring physician, clinical history
- **Drag-and-drop upload** of the radiograph
- **Fracture-only detection**: non-fracture classes ("normal", "healthy", …) and low-confidence boxes are discarded, and overlapping duplicates are merged
- **Better images**: denoising + CLAHE contrast enhancement + sharpening; fracture sites drawn with a translucent fill, corner brackets and numbered labels; zoomed crop of each finding
- **Comparison viewer**: before/after slider, side-by-side view, and the enhanced film
- **Clinical report**: findings, impression, recommendations and priority (routine / priority / urgent), shown on screen and exported as a structured PDF with patient table, images, findings table and sign-off block
- **Patient studies page**: search, filter, re-open, download or delete past studies

## Tech stack
- React 19 + Vite + React Router (frontend)
- Flask + OpenCV + ReportLab (backend)
- YOLO model: local `ultralytics` weights **or** the Roboflow hosted model
- Optional OpenAI LLM for the narrative (falls back to a deterministic template)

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
| `OPENAI_API_KEY` | optional, for LLM-drafted findings/impression |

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
