from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.services import page_image_service

router = APIRouter(prefix="/api/documents", tags=["pages"])


@router.get("/{document_id}/pages/{page_number}")
def get_page_image(document_id: str, page_number: int):
    """Send one page picture to the browser."""
    path = page_image_service.get_page_image_path(document_id, page_number)
    return FileResponse(path, media_type="image/png")
