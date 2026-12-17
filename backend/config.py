"""Central configuration, read from environment variables (or a .env file)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Load a local .env file if python-dotenv is installed (optional).
try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except ImportError:
    pass

STUDIES_DIR = BASE_DIR / "static" / "studies"
STUDIES_DIR.mkdir(parents=True, exist_ok=True)

# ---- Detection engine -------------------------------------------------------
# "auto" -> local YOLO weights if present, otherwise Roboflow hosted API.
DETECTOR = os.getenv("DETECTOR", "auto").lower()
YOLO_WEIGHTS = os.getenv("YOLO_WEIGHTS", str(BASE_DIR / "weights" / "best.pt"))
ROBOFLOW_API_KEY = os.getenv("ROBOFLOW_API_KEY", "")
ROBOFLOW_MODEL = os.getenv("ROBOFLOW_MODEL", "fracture-types-o6ich/1")

# Detections below this confidence are discarded (0-1).
CONF_THRESHOLD = float(os.getenv("CONF_THRESHOLD", "0.40"))
# Overlapping boxes above this IoU are merged (keeps the most confident one).
IOU_THRESHOLD = float(os.getenv("IOU_THRESHOLD", "0.45"))

# Class names the model may emit that do NOT mean "fracture".
NON_FRACTURE_LABELS = {
    "normal", "healthy", "no fracture", "no_fracture", "nofracture",
    "not fracture", "not_fracture", "negative", "background", "none",
}

# ---- Hugging Face second-opinion classifier (runs locally) -----------------
HF_TOKEN = os.getenv("HF_TOKEN", "")
# Set HF_MODEL= (empty) to disable the second opinion.
HF_MODEL = os.getenv("HF_MODEL", "Hemgg/bone-fracture-detection-using-xray").strip()

# ---- Narrative report (LLM: Gemini first, then OpenAI, then template) ------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# ---- Branding on the PDF ---------------------------------------------------
INSTITUTION_NAME = os.getenv("INSTITUTION_NAME", "OsteoScan AI - Radiology Department")
INSTITUTION_ADDRESS = os.getenv("INSTITUTION_ADDRESS", "AI-assisted musculoskeletal imaging")

def reload_engine_settings() -> None:
    """Re-read backend/.env so a newly added key works without a restart."""
    global DETECTOR, YOLO_WEIGHTS, ROBOFLOW_API_KEY, ROBOFLOW_MODEL
    try:
        from dotenv import load_dotenv

        load_dotenv(BASE_DIR / ".env", override=True)
    except ImportError:
        pass
    DETECTOR = os.getenv("DETECTOR", "auto").lower()
    YOLO_WEIGHTS = os.getenv("YOLO_WEIGHTS", str(BASE_DIR / "weights" / "best.pt"))
    if not os.path.isabs(YOLO_WEIGHTS):
        YOLO_WEIGHTS = str(BASE_DIR / YOLO_WEIGHTS)
    ROBOFLOW_API_KEY = os.getenv("ROBOFLOW_API_KEY", "").strip().strip('"').strip("'")
    ROBOFLOW_MODEL = os.getenv("ROBOFLOW_MODEL", "fracture-types-o6ich/1").strip()


reload_engine_settings()

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "15"))
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "bmp", "webp", "tif", "tiff"}
