from app.errors import ServiceError
from app.services import document_metadata_service, invoice_data_service, storage_service


def delete_document(document_id):
    metadata = document_metadata_service.read_metadata(document_id)
    document_metadata_service.check_ocr_not_running(metadata)
    if invoice_data_service.has_posted_invoice(document_id):
        raise ServiceError("Some invoices of this document are posted to Validation, so it cannot be deleted.",
                           409, "INVOICE_POSTED")
    storage_service.remove_path(storage_service.get_document_dir(document_id))
    return {"document_id": document_id, "deleted": True}


# ---------- Delete one page: its files and invoice go, the pages after it move up by one ----------


def delete_page(document_id, page_number):
    metadata = document_metadata_service.read_metadata(document_id)
    page_count = metadata.get("page_count") or 0
    document_metadata_service.check_ocr_not_running(metadata)
    if page_number < 1 or page_number > page_count:
        raise ServiceError("This page does not exist.", 404, "PAGE_NOT_FOUND")
    if page_count == 1:
        raise ServiceError("This is the only page of the document. Delete the document instead.",
                           409, "LAST_PAGE")
    for posted_page in invoice_data_service.posted_invoices(document_id):
        if posted_page >= page_number:
            raise ServiceError("This page, or a page after it, is posted to Validation, so this page cannot be deleted.",
                               409, "INVOICE_POSTED")

    document_dir = storage_service.get_document_dir(document_id)
    remove_page_files(document_dir, page_number)
    for number in range(page_number + 1, page_count + 1):
        move_page_files(document_dir, number, number - 1)
    invoice_data_service.remove_page(document_id, page_number)
    document_metadata_service.update_metadata(document_id, {"page_count": page_count - 1})
    return {"document_id": document_id, "page": page_number, "page_count": page_count - 1}


def image_file(document_dir, number):
    return document_dir / "pages" / f"page_{number:04d}.png"


def ocr_file(document_dir, number):
    return document_dir / "ocr" / f"page_{number:04d}.json"


def remove_page_files(document_dir, number):
    storage_service.delete_file(image_file(document_dir, number))
    storage_service.delete_file(ocr_file(document_dir, number))


def move_page_files(document_dir, old_number, new_number):
    if image_file(document_dir, old_number).exists():
        storage_service.move_file(image_file(document_dir, old_number), image_file(document_dir, new_number))
    if ocr_file(document_dir, old_number).exists():
        result = storage_service.read_json(ocr_file(document_dir, old_number))
        result["page"] = new_number
        storage_service.write_json(ocr_file(document_dir, new_number), result)
        storage_service.delete_file(ocr_file(document_dir, old_number))
