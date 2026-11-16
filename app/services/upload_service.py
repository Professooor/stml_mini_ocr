from pathlib import Path

from app import config
from app.errors import ServiceError
from app.services import storage_service, document_metadata_service


def save_upload(filename, content):
    """Check the uploaded file and save it in a new document folder."""
    extension = Path(filename or "").suffix.lower()
    if extension not in config.ALLOWED_EXTENSIONS:
        raise ServiceError("Only PDF, PNG and JPG files are allowed.",
                           status_code=400, code="UNSUPPORTED_FILE_TYPE")

    if not content:
        raise ServiceError("The file is empty.", status_code=400, code="EMPTY_FILE")

    if len(content) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise ServiceError(f"File is larger than {config.MAX_UPLOAD_MB} MB.",
                           status_code=413, code="FILE_TOO_LARGE")

    document_id = storage_service.new_document_id()
    original_dir = storage_service.get_document_dir(document_id) / "original"
    original_dir.mkdir(parents=True, exist_ok=True)

    # Our own safe name, never the user's filename.
    saved_path = original_dir / f"original{extension}"
    saved_path.write_bytes(content)

    return document_metadata_service.create_metadata(document_id, filename, extension, len(content))

