import copy
import logging
import threading
from datetime import datetime

from app.errors import ServiceError
from app.services import document_metadata_service, invoice_extraction_service, ocr_service, storage_service
from app.services import supplier_labels_service

REQUIRED_FIELDS = ["vendor_name", "subtotal"]

logger = logging.getLogger(__name__)
file_lock = threading.Lock()


def file_path(document_id):
    return storage_service.get_document_dir(document_id) / "invoice_data.json"


def find_invoice(data, page_number):
    for invoice in data["invoices"]:
        if invoice["page"] == page_number:
            return invoice
    raise ServiceError("No invoice on this page.", 404, "INVOICE_NOT_FOUND")


# ---------- Step 1: READ - OCR text -> header fields + line items ----------


def read_invoices(document_id):
    metadata = document_metadata_service.read_metadata(document_id)
    if metadata.get("ocr_status") != "done":
        raise ServiceError("Run OCR on the document first.", 409, "OCR_NOT_DONE")
    posted = posted_invoices(document_id)

    invoices = []
    for page_number in range(1, metadata["page_count"] + 1):
        if page_number in posted:
            invoices.append(posted[page_number])
            continue
        lines = ocr_service.get_page_result(document_id, page_number)["lines"]
        fields = invoice_extraction_service.extract_fields(lines)
        items = invoice_extraction_service.extract_line_items(lines)
        supplier_labels_service.apply_supplier_labels(fields, items, lines)
        invoice_extraction_service.move_total_column_to_amount(items, fields)
        invoice_extraction_service.fill_tax_from_header(items, fields)
        invoice_extraction_service.fill_grn_from_page(items, lines)
        invoice_extraction_service.fill_total_quantity_from_items(fields, items)
        invoices.append({
            "page": page_number,
            "status": "needs_review",
            "extracted": fields,
            "values": copy.deepcopy(fields),
            "extracted_line_items": items,
            "line_items": copy.deepcopy(items),
        })

    data = {"document_id": document_id, "invoices": invoices}
    storage_service.write_json(file_path(document_id), data)
    return data


def is_transferred(invoice):
    return invoice["status"] == "posted"


def posted_invoices(document_id):
    posted = {}
    if not file_path(document_id).exists():
        return posted
    for invoice in storage_service.read_json(file_path(document_id))["invoices"]:
        if is_transferred(invoice):
            posted[invoice["page"]] = invoice
    return posted


# ---------- Step 2: SHOW - the review screen loads the invoices ----------


def get_invoice_data(document_id):
    if not file_path(document_id).exists():
        return read_invoices(document_id)
    return storage_service.read_json(file_path(document_id))


def get_invoice(document_id, page_number):
    return find_invoice(get_invoice_data(document_id), page_number)


# ---------- Step 3: SAVE - the user's corrections ----------


def save_invoice(document_id, page_number, values, status, line_items=None):
    if status not in ("draft", "saved"):
        raise ServiceError("Status must be draft or saved.", 400, "INVALID_STATUS")
    for field in values:
        if field not in invoice_extraction_service.HEADER_FIELDS:
            raise ServiceError("Unknown field: " + field + ".", 400, "UNKNOWN_FIELDS", {"fields": [field]})

    with file_lock:
        data = get_invoice_data(document_id)
        invoice = find_invoice(data, page_number)
        if is_transferred(invoice):
            raise ServiceError("This invoice is posted to Validation and cannot be changed.", 409, "INVOICE_POSTED")

        invoice["values"].update(values)
        for field in list(invoice["values"]):
            if field not in invoice_extraction_service.HEADER_FIELDS:
                del invoice["values"][field]
        if status == "saved":
            check_required_fields(invoice["values"])

        if line_items is not None:
            invoice["line_items"] = []
            for line_item in line_items:
                row = {}
                for field in invoice_extraction_service.LINE_FIELDS:
                    row[field] = line_text(line_item.get(field))
                invoice["line_items"].append(row)

        invoice["status"] = status
        storage_service.write_json(file_path(document_id), data)

    if status == "saved":
        learn_supplier_labels(document_id, page_number, invoice)
    return invoice


def learn_supplier_labels(document_id, page_number, invoice):
    try:
        lines = ocr_service.get_page_result(document_id, page_number)["lines"]
        supplier_labels_service.learn_from_invoice(invoice, lines)
    except Exception:
        logger.exception("Could not learn supplier labels from document %s page %s", document_id, page_number)


def line_text(value):
    if value is None:
        return ""
    return str(value).strip()


def check_required_fields(values):
    missing = []
    for field in REQUIRED_FIELDS:
        if str(values.get(field) or "").strip() == "":
            missing.append(field)
    if missing:
        raise ServiceError("Fill in the required fields before saving.", 400, "MISSING_REQUIRED_FIELDS",
                           {"missing": missing})


# ---------- Step 4: POST - remember what "Post to Validation" did ----------


def mark_as_posted(document_id, page_number, invoice_id):
    with file_lock:
        data = get_invoice_data(document_id)
        invoice = find_invoice(data, page_number)
        invoice["status"] = "posted"
        invoice["posting"] = {
            "staging_id": invoice_id,
            "posted_at": datetime.now().isoformat(timespec="seconds"),
            "last_error": None,
        }
        storage_service.write_json(file_path(document_id), data)
        return invoice


def save_post_error(document_id, page_number, message):
    with file_lock:
        data = get_invoice_data(document_id)
        invoice = find_invoice(data, page_number)
        invoice["posting"] = {"staging_id": None, "posted_at": None, "last_error": message}
        storage_service.write_json(file_path(document_id), data)
        return invoice


# ---------- Step 5: GUARD - converting ----------


def has_posted_invoice(document_id):
    return len(posted_invoices(document_id)) > 0


# ---------- Step 6: DELETE PAGE - drop its invoice, the invoices after it move up by one page ----------


def remove_page(document_id, page_number):
    if not file_path(document_id).exists():
        return
    with file_lock:
        data = storage_service.read_json(file_path(document_id))
        invoices = []
        for invoice in data["invoices"]:
            if invoice["page"] == page_number:
                continue
            if invoice["page"] > page_number:
                invoice["page"] -= 1
            invoices.append(invoice)
        data["invoices"] = invoices
        storage_service.write_json(file_path(document_id), data)
