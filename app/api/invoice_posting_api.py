"""Invoice posting API: send a saved invoice to the Oracle staging tables ("Post to database")."""
from fastapi import APIRouter, Body

from app.api_responses import success
from app.services import invoice_posting_service

router = APIRouter(prefix="/api/documents", tags=["invoice posting"])


@router.post("/{document_id}/invoice-data/post")
def post_invoice(document_id: str, page: int = Body(..., embed=True)):
    """JSON body: {"page": 3}. Post the saved invoice of that page. It becomes read-only."""
    data = invoice_posting_service.post_invoice(document_id, page)
    return success(data, "Invoice posted to the database.")
