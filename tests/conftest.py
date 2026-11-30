"""Shared test setup.

Before the app is imported, storage and logs are pointed at a temporary folder and Oracle is
switched off, so the tests never touch real documents or the real database.
"""
import os
import sys
import tempfile
from pathlib import Path

import fitz
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TEMP_DIR = Path(tempfile.mkdtemp(prefix="mini_tests_"))
os.environ["STORAGE_DIR"] = str(TEMP_DIR / "storage")
os.environ["LOG_DIR"] = str(TEMP_DIR / "logs")
os.environ["ORACLE_ENABLED"] = "false"          # a real environment variable wins over .env

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
from app.services import document_metadata_service, login_service, storage_service  # noqa: E402


# The user of every test. No real login: the tests never reach Oracle EBS.
TEST_USER = {"username": "TEST USER",
             "responsibility": {"name": "Payables", "org_code": "T05", "org_name": "STML05",
                                "org_id": 114, "responsibility_id": 64185, "user_id": 6634}}


@pytest.fixture(autouse=True)
def logged_in(monkeypatch):
    """Every test runs as TEST_USER."""
    monkeypatch.setattr(login_service, "get_user", lambda token: TEST_USER)


@pytest.fixture(scope="session")
def client():
    """The app, with its startup steps (folders, OCR worker) done once for all tests."""
    with TestClient(main.app) as test_client:
        yield test_client


def make_pdf(pages):
    """A PDF made in memory. pages = [["line 1", "line 2"], ["page 2 line 1"]]."""
    document = fitz.open()
    for lines in pages:
        page = document.new_page()
        for number, text in enumerate(lines):
            page.insert_text((60, 80 + number * 30), text, fontsize=14)
    data = document.tobytes()
    document.close()
    return data


def upload_pdf(client, pages, name="bill.pdf"):
    """Upload a PDF and return its document id."""
    response = client.post("/api/upload", files={"file": (name, make_pdf(pages), "application/pdf")})
    assert response.status_code == 200, response.text
    return response.json()["data"]["document_id"]


def line(text, x1, y1, x2, y2, score=0.99):
    """One OCR line, the same shape that ocr_service saves."""
    return {"text": text, "score": score, "box": [x1, y1, x2, y2]}


def fake_ocr(document_id, pages):
    """Pretend OCR has finished: write ocr/page_NNNN.json for every page and mark the document done.

    pages = [[line(...), line(...)], ...]. This makes the tests fast and independent of the OCR models.
    """
    document_dir = storage_service.get_document_dir(document_id)
    (document_dir / "ocr").mkdir(exist_ok=True)
    for number, lines in enumerate(pages, start=1):
        storage_service.write_json(document_dir / "ocr" / f"page_{number:04d}.json",
                                   {"page": number, "dpi": 300, "seconds": 0.1, "lines": lines})
    document_metadata_service.update_metadata(document_id, {"page_count": len(pages), "dpi": 300,
                                                            "status": "converted", "ocr_status": "done"})


# One simple bill page, as OCR lines: a header with labels and a small items table.
BILL_PAGE = [
    line("ABC TRADERS LIMITED", 100, 40, 500, 70),
    line("Plot 12, Industrial Area, Lahore", 100, 80, 520, 105),
    line("NTN: 1234567-8", 100, 120, 300, 145),
    line("Invoice No: INV-1001", 600, 120, 900, 145),
    line("Date: 13/07/2026", 600, 160, 850, 185),
    line("Description", 100, 300, 260, 325),
    line("Qty", 400, 300, 450, 325),
    line("Rate", 520, 300, 580, 325),
    line("Amount", 650, 300, 750, 325),
    line("Printed Label", 100, 340, 300, 365),
    line("10", 410, 340, 440, 365),
    line("100.00", 510, 340, 590, 365),
    line("1,000.00", 640, 340, 760, 365),
    line("Grand Total: PKR 1,180.00", 450, 420, 800, 445),
]
