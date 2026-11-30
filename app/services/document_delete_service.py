from app.errors import ServiceError
from app.services import document_metadata_service, invoice_data_service, storage_service


def delete_document(document_id):
    metadata = document_metadata_service.read_metadata(document_id)
    if metadata.get("ocr_status") in ("queued", "running"):
        raise ServiceError(
            "OCR is still running for this document. Try again when it has finished.",
            409,
            "OCR_IN_PROGRESS",
        )
    if invoice_data_service.has_posted_invoice(document_id):
        raise ServiceError("Some invoices of this document are posted to matching, so it cannot be deleted.",
                           409, "INVOICE_POSTED")
    storage_service.remove_path(storage_service.get_document_dir(document_id))
    return {"document_id": document_id, "deleted": True}
