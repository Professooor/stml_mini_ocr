from fastapi import APIRouter
from pydantic import BaseModel

from app.api_responses import success
from app.services import label_learning_service, invoice_data_service

router = APIRouter(prefix="/api/documents", tags=["invoice data"])


class InvoiceUpdate(BaseModel):
    values: dict[str, str | None]
    status: str = "draft"
    line_items: list[dict] | None = None


@router.get("/{document_id}/invoice-data")
def get_invoice_data(document_id: str):
    return success(invoice_data_service.get_invoice_data(document_id), "Invoice data")


@router.post("/{document_id}/invoice-data/extract")
def extract_invoice_data(document_id: str):
    return success(invoice_data_service.read_invoices(document_id), "Invoice data extracted again")


@router.put("/{document_id}/invoice-data/pages/{page_number}")
def save_invoice(document_id: str, page_number: int, body: InvoiceUpdate):
    invoice = invoice_data_service.save_invoice(document_id, page_number, body.values, body.status, body.line_items)
    return success(invoice, "Invoice saved")


class NewLabel(BaseModel):
    field: str
    label: str


@router.get("/{document_id}/invoice-data/pages/{page_number}/label-suggestions")
def get_label_suggestions(document_id: str, page_number: int):
    return success(label_learning_service.suggest_labels(document_id, page_number), "Label suggestions")


@router.post("/{document_id}/labels")
def add_label(document_id: str, body: NewLabel):
    return success(label_learning_service.add_label(body.field, body.label), "Label added")
