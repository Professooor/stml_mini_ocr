from fastapi import APIRouter

from app.api_responses import success
from app.services import ocr_processing_service, ocr_service

router = APIRouter(prefix="/api/documents", tags=["ocr"])


@router.post("/{document_id}/ocr")
def run_ocr(document_id: str):
    data = ocr_processing_service.queue_ocr(document_id)
    return success(data, "OCR queued")


@router.get("/{document_id}/ocr")
def get_ocr_progress(document_id: str):
    return success(
        ocr_processing_service.get_ocr_progress(document_id), "OCR progress retrieved"
    )


@router.get("/{document_id}/ocr/pages/{page_number}")
def get_page_result(document_id: str, page_number: int):
    return success(ocr_service.get_page_result(document_id, page_number), "OCR result")
