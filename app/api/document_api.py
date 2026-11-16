from fastapi import APIRouter

from app.api_responses import success
from app.services import document_metadata_service, pdf_service
from app import config

router = APIRouter(prefix="/api/documents", tags=["documents"])

@router.get("/{document_id}")
def get_document(document_id: str):
    """Return the saved information about one document."""
    data = document_metadata_service.read_metadata(document_id)
    return success(data=data, message="Document found")

@router.get("")
def list_documents():
    """Return every uploaded document, newest first."""
    data = document_metadata_service.list_documents()
    return success(data=data, message="Documents")


@router.post("/{document_id}/convert")
def convert(document_id: str, dpi: int = config.DEFAULT_DPI):
    """Make one PNG per PDF page."""
    data = pdf_service.convert_to_images(document_id, dpi)
    return success(data=data, message="PDF converted")

