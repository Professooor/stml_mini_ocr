from fastapi import APIRouter, Body

from app.api_responses import success
from app.services import invoice_posting_service

router = APIRouter(prefix="/api/documents", tags=["invoice posting"])


@router.post("/{document_id}/invoice-data/post")
def post_invoice(document_id: str, page: int = Body(..., embed=True)):
    data = invoice_posting_service.post_invoice(document_id, page)
    return success(data, "Invoice posted to Validation.")


@router.post("/{document_id}/invoice-data/post-ok")
def post_ok_invoice(document_id: str, page: int = Body(..., embed=True)):
    data = invoice_posting_service.post_ok_invoice(document_id, page)
    return success(data, "Invoice posted to Validation.")
