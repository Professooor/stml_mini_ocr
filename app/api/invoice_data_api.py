from fastapi import APIRouter
from pydantic import BaseModel

from app.api_responses import success
from app.services import invoice_data_service

router = APIRouter(prefix="/api/documents", tags=["invoice data"])


class InvoiceUpdate(BaseModel):
    """The JSON body the browser sends when the user saves an invoice."""
    values: dict[str, str | None]
    status: str = "draft"
    line_items: list[dict] | None = None      # None = keep the line items as they are


@router.get("/{document_id}/invoice-data")
def get_invoice_data(document_id: str):
    return success(invoice_data_service.get_invoice_data(document_id), "Invoice data")


@router.post("/{document_id}/invoice-data/extract")
def extract_invoice_data(document_id: str):
    return success(invoice_data_service.read_invoices(document_id), "Invoice data extracted again")


@router.get("/{document_id}/invoice-data/pages/{page_number}")
def get_invoice(document_id: str, page_number: int):
    return success(invoice_data_service.get_invoice(document_id, page_number), "Invoice")


@router.put("/{document_id}/invoice-data/pages/{page_number}")
def save_invoice(document_id: str, page_number: int, body: InvoiceUpdate):
    invoice = invoice_data_service.save_invoice(document_id, page_number, body.values, body.status, body.line_items)
    return success(invoice, "Invoice saved")
