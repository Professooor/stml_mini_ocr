from datetime import datetime
import threading

from app.errors import ServiceError
from app.services import storage_service

_metadata_lock = threading.Lock()


def metadata_path(document_id):
    """Where the document.json of one document lives."""
    return storage_service.get_document_dir(document_id) / "document.json"


def create_metadata(document_id, original_filename, extension, size_bytes):
    """Write the first document.json right after upload."""
    now = datetime.now()
    data = {
        "document_id": document_id,
        # A short number people can read and search for, e.g. DOC-2026-0007.
        "reference_no": f"DOC-{now.year}-{storage_service.next_sequence_number():04d}",
        "original_filename": original_filename,
        "stored_file": f"original/original{extension}",
        "file_type": extension.lstrip("."),
        "size_bytes": size_bytes,
        "status": "uploaded",
        "created_at": now.isoformat(timespec="seconds"),
    }
    storage_service.write_json(metadata_path(document_id), data)
    return data


def read_metadata(document_id):
    """Load document.json, or say clearly that the document does not exist."""
    path = metadata_path(document_id)
    if not path.exists():
        raise ServiceError("Document not found.", status_code=404, code="DOCUMENT_NOT_FOUND")
    return storage_service.read_json(path)


def update_metadata(document_id, updates):
    """Change some fields in document.json. Only one thread may do this at a time."""
    with _metadata_lock:
        data = read_metadata(document_id)
        data.update(updates)
        data["updated_at"] = datetime.now().isoformat(timespec="seconds")
        storage_service.write_json(metadata_path(document_id), data)
        return data


def review_summary(document_dir):
    """Count the invoices of a document by review status (None before the first review)."""
    path = document_dir / "invoice_data.json"
    if not path.exists():
        return None
    invoices = storage_service.read_json(path).get("invoices", [])
    saved = sum(1 for item in invoices if item.get("status") == "saved")
    draft = sum(1 for item in invoices if item.get("status") == "draft")
    if invoices and saved == len(invoices):
        status = "saved"
    elif saved or draft:
        status = "draft"
    else:
        status = "needs_review"
    return {"status": status, "invoice_count": len(invoices), "saved_count": saved, "draft_count": draft}


def list_documents():
    """Return a short summary of every document, newest first."""
    documents = []
    for document_dir in storage_service.documents_root().iterdir():
        path = document_dir / "document.json"
        if not path.exists():
            continue    # a half-made folder, for example from an upload that failed
        data = storage_service.read_json(path)
        documents.append({
            "document_id": data["document_id"],
            "reference_no": data.get("reference_no"),
            "original_filename": data["original_filename"],
            "created_at": data["created_at"],
            "page_count": data.get("page_count") or 0,
            "ocr_status": data.get("ocr_status"),
            "review": review_summary(document_dir),
        })
    documents.sort(key=lambda item: item["created_at"], reverse=True)
    return documents
