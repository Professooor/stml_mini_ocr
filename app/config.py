import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env", override=False)

# ---------- App (machine values from .env) ----------
APP_NAME = "Document Automation"
HOST = os.getenv("APP_HOST", "127.0.0.1")
PORT = int(os.getenv("APP_PORT", "8001"))

# ---------- Folders ----------
STORAGE_DIR = BASE_DIR / os.getenv("STORAGE_DIR", "storage")
LOG_DIR = BASE_DIR / os.getenv("LOG_DIR", "logs")
OCR_MODEL_DIR = BASE_DIR / "models"
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
STATIC_DIR = BASE_DIR / "app" / "static"

# ---------- Upload and PDF pictures (fixed rules) ----------
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
MIN_DPI = 200
MAX_DPI = 600
DEFAULT_DPI = 200

# ---------- Our own company (the buyer printed on every bill) ----------
BUYER_TAX_NUMBERS = []
for number in os.getenv("BUYER_TAX_NUMBERS", "").split(","):
    digits = ""
    for ch in number:
        if ch.isdigit():
            digits = digits + ch
    if digits != "":
        BUYER_TAX_NUMBERS.append(digits)

# ---------- OCR ----------
OCR_DET_MODEL = "PP-OCRv6_small_det"
OCR_REC_MODEL = "PP-OCRv6_small_rec"

# ---------- Login ----------
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() == "true"

# ---------- Oracle Database (values from .env) ----------
ORACLE_ENABLED = os.getenv("ORACLE_ENABLED", "false").lower() == "true"
ORACLE_USER = os.getenv("ORACLE_USER", "")
ORACLE_PASSWORD = os.getenv("ORACLE_PASSWORD", "")
ORACLE_DSN = os.getenv("ORACLE_DSN", "")
ORACLE_CONNECT_TIMEOUT = int(os.getenv("ORACLE_CONNECT_TIMEOUT", "10"))

ORACLE_SCHEMA = os.getenv("ORACLE_SCHEMA", "").upper()

ORACLE_CLIENT_LIB_DIR = os.getenv("ORACLE_CLIENT_LIB_DIR", "")
ORACLE_CONFIG_DIR = os.getenv("ORACLE_CONFIG_DIR", "")
if ORACLE_CONFIG_DIR != "":
    ORACLE_CONFIG_DIR = str(BASE_DIR / ORACLE_CONFIG_DIR)
