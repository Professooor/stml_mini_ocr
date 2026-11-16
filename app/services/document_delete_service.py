"""Delete a document and everything that belongs to it."""
from app.errors import ServiceError
from app.services import document_metadata_service, invoice_data_service, storage_service


def delete_document(document_id):
    """Remove the whole document folder: original file, pages, OCR results and invoice data."""
    metadata = document_metadata_service.read_metadata(document_id)    # 404 if it does not exist
    if metadata.get("ocr_status") in ("queued", "running"):
        raise ServiceError(
            "OCR is still running for this document. Try again when it has finished.",
            409,
            "OCR_IN_PROGRESS",
        )
    if invoice_data_service.has_posted_invoice(document_id):
        # Keep the app's record of what was sent to the database.
        raise ServiceError("Some invoices of this document are posted to the database, so it cannot be deleted.",
                           409, "INVOICE_POSTED")
    storage_service.remove_path(storage_service.get_document_dir(document_id))
    return {"document_id": document_id, "deleted": True}
