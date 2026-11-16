"""Upload, convert, page pictures, invoice data and delete, through the API."""
from conftest import BILL_PAGE, fake_ocr, upload_pdf


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["data"]["oracle"]["enabled"] is False


def test_upload_refuses_wrong_files(client):
    wrong_type = client.post("/api/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert wrong_type.status_code == 400
    empty = client.post("/api/upload", files={"file": ("empty.pdf", b"", "application/pdf")})
    assert empty.status_code == 400


def test_convert_and_page_picture(client):
    document_id = upload_pdf(client, [["Page one"], ["Page two"]])
    response = client.post(f"/api/documents/{document_id}/convert?dpi=150")
    assert response.status_code == 200
    assert response.json()["data"]["page_count"] == 2
    picture = client.get(f"/api/documents/{document_id}/pages/2")
    assert picture.status_code == 200
    assert picture.headers["content-type"] == "image/png"
    assert client.post(f"/api/documents/{document_id}/convert?dpi=20").status_code == 400   # DPI too low


def test_bad_document_id_is_refused(client):
    assert client.get("/api/documents/..%5C..%5Capp").status_code == 400


def test_invoice_data_save_draft_and_saved(client):
    document_id = upload_pdf(client, [["x"]])
    fake_ocr(document_id, [BILL_PAGE])
    url = f"/api/documents/{document_id}/invoice-data"

    invoice = client.get(f"{url}/pages/1").json()["data"]
    assert invoice["status"] == "needs_review"
    assert invoice["values"]["invoice_number"] == "INV-1001"
    assert invoice["line_items"][0]["quantity"] == "10"

    draft = client.put(f"{url}/pages/1", json={"values": {"po_number": "PO-7"}, "status": "draft"})
    assert draft.json()["data"]["status"] == "draft"

    missing = client.put(f"{url}/pages/1", json={"values": {"total_due": None}, "status": "saved"})
    assert missing.status_code == 400
    assert missing.json()["error"]["details"]["missing"] == ["total_due"]

    saved = client.put(f"{url}/pages/1", json={"values": {"total_due": "1180.00"}, "status": "saved"})
    assert saved.json()["data"]["status"] == "saved"
    assert saved.json()["data"]["extracted"]["po_number"] is None       # what the computer read never changes


def test_delete_document(client):
    document_id = upload_pdf(client, [["x"]])
    assert client.delete(f"/api/documents/{document_id}").status_code == 200
    assert client.get(f"/api/documents/{document_id}").status_code == 404
