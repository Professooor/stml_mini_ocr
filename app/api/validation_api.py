from fastapi import APIRouter, Body, Request

from app.api_responses import success
from app.services import validation_lock_service, validation_service

router = APIRouter(prefix="/api/validation", tags=["validation"])


def who_is_asking(request):
    return request.state.user["username"], session_token(request)


def session_token(request):
    return request.cookies.get("xxda_session")


@router.get("")
def list_invoices(request: Request):
    token = session_token(request)
    invoices = validation_service.list_invoices()
    for invoice in invoices:
        invoice["locked_by"] = validation_lock_service.locked_by_other(invoice["sc_id"], token)
    return success(invoices, "Invoices retrieved")


@router.get("/batches")
def list_batches():
    return success(validation_service.list_batches(), "Batches retrieved")


@router.get("/suppliers")
def list_suppliers():
    return success(validation_service.list_suppliers(), "Suppliers retrieved")


@router.get("/suppliers/{vendor_id}/sites")
def list_sites(vendor_id: int):
    return success(validation_service.list_sites(vendor_id), "Sites retrieved")


@router.get("/currencies")
def list_currencies():
    return success(validation_service.list_currencies(), "Currencies retrieved")


@router.get("/pos")
def list_pos(vendor_id: int, vendor_site_id: int):
    return success(validation_service.list_pos(vendor_id, vendor_site_id), "POs retrieved")


@router.get("/pos/{po_header_id}/lines")
def list_po_lines(po_header_id: int):
    return success(validation_service.list_po_lines(po_header_id), "PO lines retrieved")


@router.get("/pos/{po_header_id}/grns")
def find_grn(po_header_id: int, receipt_num: str):
    return success(validation_service.find_grn(po_header_id, receipt_num), "GRN retrieved")


@router.get("/pos/{po_header_id}/lines/{po_line_id}/grns")
def list_grns(po_header_id: int, po_line_id: int):
    return success(validation_service.list_grns(po_header_id, po_line_id), "GRNs retrieved")


@router.get("/posted")
def find_posted_invoice(vendor_id: int, invoice_num: str):
    found = validation_service.find_posted_invoice(vendor_id, invoice_num.strip())
    return success(found, "Posted invoice checked")


@router.get("/{sc_id}")
def get_invoice(request: Request, sc_id: int):
    username, token = who_is_asking(request)
    validation_lock_service.take_lock(sc_id, username, token)
    return success(validation_service.get_invoice(sc_id), "Invoice retrieved")


@router.post("/{sc_id}/lock")
def keep_lock(request: Request, sc_id: int):
    username, token = who_is_asking(request)
    validation_lock_service.take_lock(sc_id, username, token)
    return success(None, "Invoice locked")


@router.post("/{sc_id}/unlock")
def release_lock(request: Request, sc_id: int):
    validation_lock_service.release_lock(sc_id, session_token(request))
    return success(None, "Invoice unlocked")


@router.put("/{sc_id}")
def save_invoice(request: Request, sc_id: int,
                 batch_name: str = Body(..., embed=True), vendor_name: str = Body("", embed=True),
                 vendor_site_code: str = Body("", embed=True), currency_code: str = Body("", embed=True),
                 lines: list[dict] = Body([], embed=True), ntn: str = Body("", embed=True),
                 strn: str = Body("", embed=True), invoice_num: str = Body("", embed=True),
                 invoice_date: str = Body("", embed=True), fbr_invoice_no: str = Body("", embed=True)):
    username, token = who_is_asking(request)
    validation_lock_service.take_lock(sc_id, username, token)
    typed = {"ntn": ntn.strip(), "strn": strn.strip(), "invoice_num": invoice_num.strip(),
             "invoice_date": invoice_date.strip(), "fbr_invoice_no": fbr_invoice_no.strip()}
    data = validation_service.save_invoice(sc_id, batch_name, vendor_name, vendor_site_code, currency_code, lines, typed)
    return success(data, "Invoice saved")


@router.post("/{sc_id}/transfer")
def transfer_invoice(request: Request, sc_id: int):
    username, token = who_is_asking(request)
    validation_lock_service.take_lock(sc_id, username, token)
    data = validation_service.transfer_invoice(sc_id)
    return success(data, "Invoice posted to EBS")
