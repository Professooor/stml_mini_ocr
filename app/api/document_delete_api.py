from fastapi import APIRouter

from app.api_responses import success
from app.services import document_delete_service

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.delete("/{document_id}")
def delete_document(document_id: str):
    data = document_delete_service.delete_document(document_id)
    return success(data, "Document deleted")


@router.delete("/{document_id}/pages/{page_number}")
def delete_page(document_id: str, page_number: int):
    data = document_delete_service.delete_page(document_id, page_number)
    return success(data, "Page deleted")
