"""Settings of the app.

Secrets and values that differ per machine (database password, port, folders) live in the .env file.
This file only reads them, gives each a safe default, and holds the fixed rules of the app.
Never put a password in this file.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Read the .env file of the project folder. It never overrides a variable that is already set.
load_dotenv(BASE_DIR / ".env", override=False)

# ---------- App (machine values from .env) ----------
APP_NAME = "Document Automation"
HOST = os.getenv("APP_HOST", "127.0.0.1")
PORT = int(os.getenv("APP_PORT", "8001"))

# ---------- Folders ----------
STORAGE_DIR = BASE_DIR / os.getenv("STORAGE_DIR", "storage")
LOG_DIR = BASE_DIR / os.getenv("LOG_DIR", "logs")            # logs/app.log
OCR_MODEL_DIR = BASE_DIR / "models"
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
STATIC_DIR = BASE_DIR / "app" / "static"

# ---------- Upload and PDF pictures (fixed rules) ----------
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
MIN_DPI = 75
MAX_DPI = 600
DEFAULT_DPI = 75

# ---------- Our own company (the buyer printed on every bill) ----------
# Our NTN and STRN, comma separated. Extraction skips them, so they never land in the Supplier fields.
BUYER_TAX_NUMBERS = []
for number in os.getenv("BUYER_TAX_NUMBERS", "").split(","):
    digits = "".join(ch for ch in number if ch.isdigit())
    if digits:
        BUYER_TAX_NUMBERS.append(digits)

# ---------- OCR ----------
OCR_DET_MODEL = "PP-OCRv6_small_det"
OCR_REC_MODEL = "PP-OCRv6_small_rec"

# ---------- Oracle Database (optional: everything else works without it; values from .env) ----------
ORACLE_ENABLED = os.getenv("ORACLE_ENABLED", "false").strip().lower() == "true"
ORACLE_USER = os.getenv("ORACLE_USER", "").strip()
ORACLE_PASSWORD = os.getenv("ORACLE_PASSWORD", "").strip()
ORACLE_DSN = os.getenv("ORACLE_DSN", "").strip()                          # host:port/service
ORACLE_CLIENT_LIB_DIR = os.getenv("ORACLE_CLIENT_LIB_DIR", "").strip()    # empty = Thin mode
_oracle_config_dir = os.getenv("ORACLE_CONFIG_DIR", "").strip()           # Thick mode: folder with sqlnet.ora
ORACLE_CONFIG_DIR = str((BASE_DIR / _oracle_config_dir).resolve()) if _oracle_config_dir else ""
ORACLE_CONNECT_TIMEOUT = int(os.getenv("ORACLE_CONNECT_TIMEOUT", "10"))
ORACLE_SCHEMA = os.getenv("ORACLE_SCHEMA", "").strip().upper()            # owner of the XXDA tables (empty = ORACLE_USER)
if ORACLE_SCHEMA:   # a plain Oracle name: starts with A-Z, then A-Z 0-9 _ $ #, at most 128 characters
    if len(ORACLE_SCHEMA) > 128 or not ("A" <= ORACLE_SCHEMA[0] <= "Z"):
        raise ValueError("ORACLE_SCHEMA must be a plain Oracle schema name.")
    for _character in ORACLE_SCHEMA:
        if _character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_$#":
            raise ValueError("ORACLE_SCHEMA must be a plain Oracle schema name.")
APP_USER_NAME = os.getenv("APP_USER_NAME", "document-automation").strip()[:100]   # stored as POSTED_BY
