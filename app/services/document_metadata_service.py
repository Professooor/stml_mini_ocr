from datetime import datetime
import threading

from app.errors import ServiceError
from app.current_login import login_value
from app.services import storage_service

_metadata_lock = threading.Lock()


def metadata_path(document_id):
    return storage_service.get_document_dir(document_id) / "document.json"


def create_metadata(document_id, original_filename, extension, size_bytes):
    now = datetime.now()
    data = {
        "document_id": document_id,
        "org_id": login_value("org_id"),
        "original_filename": original_filename,
        "stored_file": f"original/original{extension}",
        "file_type": extension.lstrip("."),
        "size_bytes": size_bytes,
        "status": "uploaded",
        "creation_date": now.isoformat(timespec="seconds"),
    }
    storage_service.write_json(metadata_path(document_id), data)
    return data


def read_metadata(document_id):
    path = metadata_path(document_id)
    if not path.exists():
        raise ServiceError("Document not found.", status_code=404, code="DOCUMENT_NOT_FOUND")
    return storage_service.read_json(path)


def read_my_metadata(document_id):
    data = read_metadata(document_id)
    if data.get("org_id") != login_value("org_id"):
        raise ServiceError("Document not found.", status_code=404, code="DOCUMENT_NOT_FOUND")
    return data


def check_ocr_not_running(metadata):
    if metadata.get("ocr_status") in ("queued", "running"):
        raise ServiceError("OCR is still running for this document. Try again when it has finished.",
                           409, "OCR_IN_PROGRESS")


def update_metadata(document_id, updates):
    with _metadata_lock:
        data = read_metadata(document_id)
        data.update(updates)
        data["last_update_date"] = datetime.now().isoformat(timespec="seconds")
        storage_service.write_json(metadata_path(document_id), data)
        return data


def review_summary(document_dir):
    path = document_dir / "invoice_data.json"
    if not path.exists():
        return None
    invoices = storage_service.read_json(path).get("invoices", [])
    posted = sum(1 for item in invoices if item.get("status") == "posted")
    saved = sum(1 for item in invoices if item.get("status") == "saved") + posted
    draft = sum(1 for item in invoices if item.get("status") == "draft")
    ok = sum(1 for item in invoices if item.get("status") != "posted" and is_complete(item))
    if invoices and saved == len(invoices):
        status = "saved"
    elif saved or draft:
        status = "draft"
    else:
        status = "needs_review"
    first_values = invoices[0].get("values", {}) if invoices else {}
    return {"status": status, "invoice_count": len(invoices), "saved_count": saved, "draft_count": draft,
            "posted_count": posted, "ok_count": ok,
            "vendor_name": first_values.get("vendor_name", ""),
            "total_due": first_values.get("total_due", "")}


# ---------- OK invoice: every field of the batch card is filled ----------

OK_HEADER_FIELDS = ["vendor_name", "supplier_ntn", "po_number", "subtotal"]
OK_LINE_FIELDS = ["grn_number", "description", "quantity", "rate", "amount"]


def is_complete(invoice):
    values = invoice.get("values", {})
    for field in OK_HEADER_FIELDS:
        if is_empty(values.get(field)):
            return False
    lines = invoice.get("line_items", [])
    if len(lines) == 0:
        return False
    for line in lines:
        for field in OK_LINE_FIELDS:
            if is_empty(line.get(field)):
                return False
    return True


def is_empty(value):
    return str(value or "").strip() == ""


def is_fully_posted(review):
    if review is None or review["invoice_count"] == 0:
        return False
    return review["posted_count"] == review["invoice_count"]


def list_documents():
    my_org_id = login_value("org_id")
    my_documents = []
    for document_dir in storage_service.documents_root().iterdir():
        path = document_dir / "document.json"
        if not path.exists():
            continue
        data = storage_service.read_json(path)
        if data.get("org_id") != my_org_id:
            continue
        my_documents.append(data)
    my_documents.sort(key=lambda item: item["creation_date"])

    first_uploads = {}
    documents = []
    for data in my_documents:
        document_dir = storage_service.get_document_dir(data["document_id"])
        first_upload_date = find_first_upload(data, first_uploads)
        review = review_summary(document_dir)
        if is_fully_posted(review):
            continue
        documents.append({
            "document_id": data["document_id"],
            "original_filename": data["original_filename"],
            "creation_date": data["creation_date"],
            "page_count": data.get("page_count") or 0,
            "dpi": data.get("dpi"),
            "ocr_status": data.get("ocr_status"),
            "review": review,
            "first_upload_date": first_upload_date,
        })
    documents.sort(key=lambda item: item["creation_date"], reverse=True)
    return documents


# ---------- Duplicate check: a file with the same name uploaded more than once ----------


def find_first_upload(data, first_uploads):
    name = simple_file_name(data["original_filename"])
    if name in first_uploads:
        return first_uploads[name]
    first_uploads[name] = data["creation_date"]
    return None


def simple_file_name(name):
    return " ".join(str(name or "").lower().split())
