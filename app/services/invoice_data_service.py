"""Keep the invoices of a document in invoice_data.json (one page = one invoice).

The steps of one invoice, in the order of this file:
    Step 1  read_invoices()      OCR is done -> read the header and lines of every page   (status: needs_review)
    Step 2  get_invoice_data()   the review screen loads the invoices (get_invoice() = one page)
    Step 3  save_invoice()       "Save as draft" -> draft,  "Save changes" -> saved
    Step 4  mark_as_posted()     "Post to database" worked -> posted (it can never change again)
            save_post_error()    "Post to database" failed -> it stays "saved", with the error
    Step 5  has_posted_invoice() converting or deleting the document is refused when something is posted

Every invoice keeps two copies:
    what the computer read:   "extracted"  (header fields)   "extracted_line_items"  (table rows)
    what the user corrected:  "values"                       "line_items"

invoice_data.json looks like this:
    {"document_id": "...", "invoices": [
        {"page": 1, "status": "needs_review",
         "extracted": {...}, "values": {...},
         "extracted_line_items": [{...}], "line_items": [{...}],
         "posting": {"staging_id": 11, "posted_at": "...", "last_error": null}}   <- only after a post
    ]}
"""
import copy
import threading
from datetime import datetime

from app.errors import ServiceError
from app.services import document_metadata_service, invoice_extraction_service, ocr_service, storage_service

# A "saved" invoice must have these fields filled in. A "draft" may have gaps.
REQUIRED_FIELDS = ["vendor_name", "invoice_number", "invoice_date", "total_due"]

# Two saves at the same moment could overwrite each other,
# so only one at a time may read, change and write invoice_data.json.
file_lock = threading.Lock()


def file_path(document_id):
    """storage/documents/<id>/invoice_data.json"""
    return storage_service.get_document_dir(document_id) / "invoice_data.json"


def find_invoice(data, page_number):
    """The invoice of one page, from the loaded file."""
    for invoice in data["invoices"]:
        if invoice["page"] == page_number:
            return invoice
    raise ServiceError("No invoice on this page.", 404, "INVOICE_NOT_FOUND")


# =====================================================================================
# Step 1: READ - OCR text -> header fields + line items (status "needs_review")
#         First visit of the review screen, or the "Re-read invoice" button.
# =====================================================================================

def read_invoices(document_id):
    """Read every page from its OCR text and save the invoices. A posted invoice is kept as it is."""
    metadata = document_metadata_service.read_metadata(document_id)
    if metadata.get("ocr_status") != "done":
        raise ServiceError("Run OCR on the document first.", 409, "OCR_NOT_DONE")
    posted = posted_invoices(document_id)

    invoices = []
    for page_number in range(1, metadata["page_count"] + 1):
        if page_number in posted:
            invoices.append(posted[page_number])          # never read a posted invoice again
            continue
        lines = ocr_service.get_page_result(document_id, page_number)["lines"]
        fields = invoice_extraction_service.extract_fields(lines)        # header data
        items = invoice_extraction_service.extract_line_items(lines)     # line data
        invoices.append({
            "page": page_number,
            "status": "needs_review",
            "extracted": fields,                          # what the computer read (never changed)
            "values": copy.deepcopy(fields),              # a separate copy that the user corrects
            "extracted_line_items": items,
            "line_items": copy.deepcopy(items),
        })

    data = {"document_id": document_id, "invoices": invoices}
    storage_service.write_json(file_path(document_id), data)
    return data


def posted_invoices(document_id):
    """{page number: invoice} of the posted invoices. Empty when nothing is posted (or nothing is read yet)."""
    posted = {}
    if not file_path(document_id).exists():
        return posted
    for invoice in storage_service.read_json(file_path(document_id))["invoices"]:
        if invoice["status"] == "posted":
            posted[invoice["page"]] = invoice
    return posted


# =====================================================================================
# Step 2: SHOW - the review screen loads the invoices
# =====================================================================================

def get_invoice_data(document_id):
    """All invoices of the document. The first time, they are read from the OCR text (Step 1)."""
    if not file_path(document_id).exists():
        return read_invoices(document_id)
    return storage_service.read_json(file_path(document_id))


def get_invoice(document_id, page_number):
    """The invoice of one page."""
    return find_invoice(get_invoice_data(document_id), page_number)


# =====================================================================================
# Step 3: SAVE - the user's corrections ("draft" or "saved")
# =====================================================================================

def save_invoice(document_id, page_number, values, status, line_items=None):
    """Save the user's corrections for one invoice ("Save as draft" or "Save changes")."""
    # 3a. Check the request.
    if status not in ("draft", "saved"):
        raise ServiceError("Status must be draft or saved.", 400, "INVALID_STATUS")
    for field in values:
        if field not in invoice_extraction_service.HEADER_FIELDS:
            raise ServiceError("Unknown field: " + field + ".", 400, "UNKNOWN_FIELDS", {"fields": [field]})

    with file_lock:
        # 3b. Load the invoice. A posted invoice cannot change.
        data = get_invoice_data(document_id)
        invoice = find_invoice(data, page_number)
        if invoice["status"] == "posted":
            raise ServiceError("This invoice is posted to the database and cannot be changed.", 409, "INVOICE_POSTED")

        # 3c. Header: the user's changes on top of the old values. "saved" needs the required fields.
        invoice["values"].update(values)
        if status == "saved":
            check_required_fields(invoice["values"])

        # 3d. Lines (only when the screen sent them): keep the 9 line fields, as text.
        if line_items is not None:
            invoice["line_items"] = []
            for line_item in line_items:
                row = {}
                for field in invoice_extraction_service.LINE_FIELDS:
                    row[field] = str(line_item.get(field) or "").strip()
                invoice["line_items"].append(row)

        # 3e. New status, write the file.
        invoice["status"] = status
        storage_service.write_json(file_path(document_id), data)
        return invoice


def check_required_fields(values):
    """Stop with the list of empty required fields, e.g. {"missing": ["total_due"]}."""
    missing = []
    for field in REQUIRED_FIELDS:
        if not values.get(field):
            missing.append(field)
    if missing:
        raise ServiceError("Fill in the required fields before saving.", 400, "MISSING_REQUIRED_FIELDS",
                           {"missing": missing})


# =====================================================================================
# Step 4: POST - remember what "Post to database" did (invoice_posting_service calls these)
# =====================================================================================

def mark_as_posted(document_id, page_number, invoice_id):
    """The post worked: status "posted", with the INVOICE_ID that Oracle gave it."""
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
    """The post failed: the invoice stays "saved" (it can be posted again) and the screen shows the error."""
    with file_lock:
        data = get_invoice_data(document_id)
        invoice = find_invoice(data, page_number)
        invoice["posting"] = {"staging_id": None, "posted_at": None, "last_error": message}
        storage_service.write_json(file_path(document_id), data)
        return invoice


# =====================================================================================
# Step 5: GUARD - converting (pdf_service) and deleting (document_delete_service) ask this first
# =====================================================================================

def has_posted_invoice(document_id):
    """True when any invoice of the document is already posted to the database."""
    return len(posted_invoices(document_id)) > 0
