"""The whole path with the real OCR models: upload -> convert -> OCR -> invoice data.

Skipped when the models folder is missing (for example on a machine where it was not copied yet).
"""
import time

import pytest

from app import config
from conftest import upload_pdf

MODELS_READY = (config.OCR_MODEL_DIR / f"{config.OCR_DET_MODEL}_onnx").exists()


@pytest.mark.skipif(not MODELS_READY, reason="OCR models are not in the models folder")
def test_real_ocr_reads_a_bill(client):
    document_id = upload_pdf(client, [["ABC TRADERS LIMITED", "Invoice No: INV-2002", "Date: 13/07/2026",
                                       "Grand Total: PKR 2,500.00"]])
    assert client.post(f"/api/documents/{document_id}/convert?dpi=200").status_code == 200
    assert client.post(f"/api/documents/{document_id}/ocr").status_code == 200

    for _ in range(120):                                  # wait up to 2 minutes for the OCR worker
        status = client.get(f"/api/documents/{document_id}/ocr").json()["data"]["ocr_status"]
        if status in ("done", "failed"):
            break
        time.sleep(1)
    assert status == "done"

    values = client.get(f"/api/documents/{document_id}/invoice-data").json()["data"]["invoices"][0]["values"]
    assert values["invoice_number"] == "INV-2002"
    assert values["invoice_date"] == "2026-07-13"
    assert values["total_due"] == "2500.00"
