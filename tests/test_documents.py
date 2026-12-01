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
    response = client.post(f"/api/documents/{document_id}/convert?dpi=200")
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

    invoice = client.get(url).json()["data"]["invoices"][0]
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


def test_picture_upload_becomes_one_page(client):
    import io
    from PIL import Image
    for name, kind in [("bill.png", "PNG"), ("bill.jpg", "JPEG"), ("bill.jpeg", "JPEG")]:
        buffer = io.BytesIO()
        Image.new("RGB", (200, 100), "white").save(buffer, kind)
        uploaded = client.post("/api/upload", files={"file": (name, buffer.getvalue(), "image/" + kind.lower())})
        assert uploaded.status_code == 200, name
        document_id = uploaded.json()["data"]["document_id"]
        converted = client.post(f"/api/documents/{document_id}/convert")           # no DPI to choose for a picture
        assert converted.status_code == 200, name
        assert converted.json()["data"]["page_count"] == 1
        assert client.get(f"/api/documents/{document_id}/pages/1").headers["content-type"] == "image/png"


def test_picture_dpi_is_read_from_the_file(client):
    import io
    from PIL import Image
    # (size, DPI written in the file, DPI we expect)
    cases = [((200, 100), 300, 300),          # a scan
             ((200, 100), 72, None),          # a phone or screen picture: not a real DPI
             ((200, 100), None, None),        # nothing written
             ((8000, 100), 600, 300)]         # made smaller, 8000 -> 4000: half the DPI
    for size, written, expected in cases:
        buffer = io.BytesIO()
        options = {"dpi": (written, written)} if written else {}
        Image.new("RGB", size, "white").save(buffer, "PNG", **options)
        uploaded = client.post("/api/upload", files={"file": ("bill.png", buffer.getvalue(), "image/png")})
        document_id = uploaded.json()["data"]["document_id"]
        converted = client.post(f"/api/documents/{document_id}/convert")
        assert converted.json()["data"]["dpi"] == expected, (size, written)


def test_broken_picture_dpi_is_ignored():
    from app.services.pdf_service import read_picture_dpi

    class Picture:
        info = {}

    for broken in [(float("nan"), 1), (float("inf"), 1), (None, None), (), (0, 0)]:
        picture = Picture()
        picture.info = {"dpi": broken}
        if broken == ():
            picture.info = {}
        assert read_picture_dpi(picture) is None, broken


def test_pages_and_api_need_a_login(client, monkeypatch):
    from app.services import login_service
    monkeypatch.setattr(login_service, "get_user", lambda token: None)
    assert client.get("/api/documents").status_code == 401
    assert client.get("/review", follow_redirects=False).status_code == 303
    assert client.get("/login").status_code == 200
    assert client.get("/api/health").status_code == 200     # the install check calls it without a login


def test_upload_page_offers_every_allowed_extension(client):
    page = client.get("/").text
    assert 'accept=".jpeg,.jpg,.pdf,.png"' in page


def test_see_through_png_gets_a_white_background(client):
    import io
    from PIL import Image
    buffer = io.BytesIO()
    Image.new("RGBA", (200, 100), (0, 0, 0, 0)).save(buffer, "PNG")       # fully see-through
    uploaded = client.post("/api/upload", files={"file": ("clear.png", buffer.getvalue(), "image/png")})
    document_id = uploaded.json()["data"]["document_id"]
    assert client.post(f"/api/documents/{document_id}/convert").status_code == 200
    page = client.get(f"/api/documents/{document_id}/pages/1").content
    assert Image.open(io.BytesIO(page)).getpixel((5, 5)) == (255, 255, 255)   # white, not black


def test_damaged_picture_is_not_stuck_on_converting(client):
    uploaded = client.post("/api/upload", files={"file": ("broken.png", b"not a picture", "image/png")})
    if uploaded.status_code != 200:
        return                                             # the upload check already refused it: fine too
    document_id = uploaded.json()["data"]["document_id"]
    assert client.post(f"/api/documents/{document_id}/convert").status_code == 400
    assert client.get(f"/api/documents/{document_id}").json()["data"]["status"] == "uploaded"


def test_damaged_pdf_is_not_stuck_on_converting(client):
    uploaded = client.post("/api/upload", files={"file": ("broken.pdf", b"%PDF-1.4 broken", "application/pdf")})
    if uploaded.status_code != 200:
        return                                             # the upload check already refused it: fine too
    document_id = uploaded.json()["data"]["document_id"]
    assert client.post(f"/api/documents/{document_id}/convert?dpi=200").status_code == 400
    assert client.get(f"/api/documents/{document_id}").json()["data"]["status"] == "uploaded"
