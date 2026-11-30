import fitz

from app import config
from app.errors import ServiceError
from app.services import document_metadata_service, invoice_data_service, storage_service


def convert_to_images(document_id, dpi):
    metadata = document_metadata_service.read_metadata(document_id)
    is_picture = metadata["file_type"] != "pdf"

    if not is_picture and not (config.MIN_DPI <= dpi <= config.MAX_DPI):
        raise ServiceError(
            f"DPI must be between {config.MIN_DPI} and {config.MAX_DPI}.",
            status_code=400,
            code="INVALID_DPI",
        )

    if metadata.get("page_count") and (is_picture or metadata.get("dpi") == dpi):
        return metadata

    if metadata.get("ocr_status") in ("queued", "running"):
        raise ServiceError("OCR is still running for this document. Try again when it has finished.",
                           409, "OCR_IN_PROGRESS")
    if invoice_data_service.has_posted_invoice(document_id):
        raise ServiceError("Some invoices of this document are posted to matching, so it cannot be converted again.",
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

    old_invoice_data = invoice_data_service.file_path(document_id)
    if old_invoice_data.exists():
        old_invoice_data.unlink()

    pages_dir.mkdir(exist_ok=True)

    try:
        if is_picture:
            page_count = 1
            dpi = save_picture_as_page(pdf_path, pages_dir / "page_0001.png")
        else:
            page_count = save_pdf_pages(pdf_path, pages_dir, dpi)
    except Exception:
        document_metadata_service.update_metadata(document_id, {"status": "uploaded"})
        raise

    return document_metadata_service.update_metadata(
        document_id,
         {"status": "converted", "page_count": page_count, "dpi": dpi},
    )


def save_pdf_pages(pdf_path, pages_dir, dpi):
    try:
        pdf = fitz.open(pdf_path)
    except Exception:
        raise ServiceError("The PDF could not be read. Is the file damaged?", 400, "BAD_PDF")
    try:
        for index, page in enumerate(pdf, start=1):
            picture = page.get_pixmap(dpi=dpi)
            picture.save(pages_dir / f"page_{index:04d}.png")
        return len(pdf)
    finally:
        pdf.close()


MAX_PICTURE_SIZE = 4000


def read_picture_dpi(picture):
    if "dpi" not in picture.info:
        return None
    try:
        dpi = round(float(picture.info["dpi"][0]))
    except (TypeError, ValueError, ArithmeticError):
        return None
    if dpi < 100 or dpi > 1200:
        return None
    return dpi


def save_picture_as_page(source_path, page_path):
    from PIL import Image, ImageOps

    try:
        with Image.open(source_path) as picture:
            dpi = read_picture_dpi(picture)
            upright = ImageOps.exif_transpose(picture)
            size_before = max(upright.size)
            upright.thumbnail((MAX_PICTURE_SIZE, MAX_PICTURE_SIZE))
            if dpi is not None:
                dpi = round(dpi * max(upright.size) / size_before)
            on_white = Image.new("RGB", upright.size, "white")
            with_alpha = upright.convert("RGBA")
            on_white.paste(with_alpha, mask=with_alpha.getchannel("A"))
            on_white.save(page_path)
            return dpi
    except Exception:
        raise ServiceError("The picture could not be read. Is the file damaged?", 400, "BAD_PICTURE")
