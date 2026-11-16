from app.errors import ServiceError
from app.services import document_metadata_service, storage_service


def get_page_image_path(document_id, page_number):
    """Return the PNG path of one page, after checking the page exists."""
    metadata = document_metadata_service.read_metadata(document_id)
    page_count = metadata.get("page_count", 0)

    if page_count == 0:
        raise ServiceError("This document has no page images yet. Convert it first.",
                           status_code=409, code="NOT_CONVERTED")

    if not (1 <= page_number <= page_count):
        raise ServiceError(f"Page must be between 1 and {page_count}.",
                           status_code=404, code="PAGE_NOT_FOUND")

    return storage_service.get_document_dir(document_id) / "pages" / f"page_{page_number:04d}.png"
