from fastapi import APIRouter

from app.api_responses import success
from app.services import document_delete_service

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.delete("/{document_id}")
def delete_document(document_id: str):
    """Delete a document and all its files."""
    data = document_delete_service.delete_document(document_id)
    return success(data, "Document deleted")
