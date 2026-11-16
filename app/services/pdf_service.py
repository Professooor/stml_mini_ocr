import fitz  # PyMuPDF

from app import config
from app.errors import ServiceError
from app.services import document_metadata_service, invoice_data_service, storage_service


def convert_to_images(document_id, dpi):
    """Turn every page of the uploaded PDF into pages/page_0001.png, page_0002.png, ..."""
    if not (config.MIN_DPI <= dpi <= config.MAX_DPI):
        raise ServiceError(
            f"DPI must be between {config.MIN_DPI} and {config.MAX_DPI}.",
            status_code=400,
            code="INVALID_DPI",
        )

    metadata = document_metadata_service.read_metadata(document_id)

    if metadata["file_type"] != "pdf":
        raise ServiceError(
            "Only PDF files can be converted.", status_code=400, code="NOT_A_PDF"
        )

    if metadata.get("dpi") == dpi and metadata.get("page_count"):
        return metadata

    # New pictures would be pulled away from under a running OCR, or from invoices already in the database.
    if metadata.get("ocr_status") in ("queued", "running"):
        raise ServiceError("OCR is still running for this document. Try again when it has finished.",
                           409, "OCR_IN_PROGRESS")
    if invoice_data_service.has_posted_invoice(document_id):
        raise ServiceError("Some invoices of this document are posted to the database, so it cannot be converted again.",
                           409, "INVOICE_POSTED")

    document_dir = storage_service.get_document_dir(document_id)
    pdf_path = document_dir / metadata["stored_file"]
    pages_dir = document_dir / "pages"

    document_metadata_service.update_metadata(
         document_id, {"status": "converting", "page_count": 0, "dpi": None, "ocr_status": None}
    )

    if pages_dir.exists():
        for old_file in pages_dir.glob("page_*.png"):
            old_file.unlink()

    ocr_dir = document_dir / "ocr"
    if ocr_dir.exists():
        for old_result in ocr_dir.glob("page_*.json"):
            old_result.unlink()

    # The invoice data was read from the old pictures; it is read again after the new OCR.
    old_invoice_data = invoice_data_service.file_path(document_id)
    if old_invoice_data.exists():
        old_invoice_data.unlink()

    pages_dir.mkdir(exist_ok=True)

    pdf = fitz.open(pdf_path)
    try:
        for index, page in enumerate(pdf, start=1):
            picture = page.get_pixmap(dpi=dpi)
            picture.save(pages_dir / f"page_{index:04d}.png")
        page_count = len(pdf)
    finally:
        pdf.close()

    return document_metadata_service.update_metadata(
        document_id,
         {"status": "converted", "page_count": page_count, "dpi": dpi},
    )
