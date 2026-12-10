import logging
import threading
import time
from datetime import date
from decimal import Decimal, InvalidOperation

import oracledb

from app import config
from app.current_login import login_value
from app.errors import ServiceError
from app.services import document_metadata_service, invoice_data_service, ocr_service, oracle_db_service

logger = logging.getLogger(__name__)

NO_EBS_LOGIN = -1

post_lock = threading.Lock()

VALIDATE_NTN_FUNCTION = "STM_CUST.STM_INV_SCAN_PKG.VALIDATE_NTN"


# ---------- The SQL, written the way you would write it in SQL Developer ----------

INSERT_HEADER_SQL = """
INSERT INTO {owner}AP_INV_SCAN_H (
    SC_ID, ORG_ID, RESP_ID, MATCH_TYPE,
    SC_VENDOR_NAME, SC_NTN, SC_STRN, SC_ADDRESS,
    SC_INVOICE_NO, SC_INVOICE_DATE, SC_FBR_INVOICE_NO, SC_PO_NUMBER, SC_CURRENCY_CODE,
    SC_VALUE_EXCL_TAX, SC_SALES_TAX, SC_VALUE_INCL_TAX, SC_TAX_RATE, SC_DISCOUNT_AMOUNT, SC_FURTHER_TAX,
    SC_QUANTITY,
    SC_DOC_ID, SC_FIRST_PAGE, SC_LAST_PAGE, SC_SOURCE_FILE,
    SC_OCR_CONFIDENCE, SC_OCR_DPI, SC_OCR_COMPLETED_DATE,
    TRANSFERRED_BY, TRANSFERRED_DATE,
    CREATED_BY, CREATION_DATE, LAST_UPDATED_BY, LAST_UPDATE_DATE, LAST_UPDATE_LOGIN
) VALUES (
    {owner}AP_INV_SCAN_H_S.NEXTVAL, :org_id, :resp_id, :match_type,
    :vendor_name, :ntn, :strn, :address,
    :invoice_no, :invoice_date, :fbr_invoice_no, :po_number, :currency_code,
    :value_excl_tax, :sales_tax, :value_incl_tax, :tax_rate, :discount_amount, :further_tax,
    :quantity,
    :doc_id, :first_page, :last_page, :source_file,
    :ocr_confidence, :ocr_dpi, SYSTIMESTAMP - NUMTODSINTERVAL(:ocr_seconds_ago, 'SECOND'),
    :user_id, SYSDATE,
    :user_id, SYSDATE, :user_id, SYSDATE, :login_id
)
RETURNING SC_ID INTO :new_sc_id"""

INSERT_LINE_SQL = """
INSERT INTO {owner}AP_INV_SCAN_L (
    SC_LINE_ID, SC_ID, SC_LINE_NO,
    SC_PO_NUMBER, SC_GRN_NUMBER, SC_DESC, SC_HS_CODE, SC_UOM, SC_QUANTITY, SC_UNIT_PRICE,
    SC_VALUE_EXCL_TAX, SC_TAX_RATE, SC_SALES_TAX, SC_VALUE_INCL_TAX,
    SC_LINE_SOURCE, SC_SOURCE_PAGE,
    TRANSFERRED_BY, TRANSFERRED_DATE,
    CREATED_BY, CREATION_DATE, LAST_UPDATED_BY, LAST_UPDATE_DATE, LAST_UPDATE_LOGIN
) VALUES (
    {owner}AP_INV_SCAN_L_S.NEXTVAL, :sc_id, :line_no,
    :po_number, :sc_grn_number, :line_desc, :hs_code, :uom, :quantity, :unit_price,
    :value_excl_tax, :tax_rate, :sales_tax, :value_incl_tax,
    :line_source, :source_page,
    :user_id, SYSDATE,
    :user_id, SYSDATE, :user_id, SYSDATE, :login_id
)"""


# ---------- Which form field goes into which bind ----------

HEADER_FIELD_TO_BIND = {
    "vendor_name": "vendor_name",
    "supplier_ntn": "ntn",
    "supplier_strn": "strn",
    "supplier_address": "address",
    "invoice_number": "invoice_no",
    "invoice_date": "invoice_date",
    "fbr_invoice_number": "fbr_invoice_no",
    "po_number": "po_number",
    "currency": "currency_code",
    "subtotal": "value_excl_tax",
    "tax": "sales_tax",
    "total_due": "value_incl_tax",
    "sales_tax_rate": "tax_rate",
    "discount": "discount_amount",
    "further_tax": "further_tax",
    "total_quantity": "quantity",
}

LINE_FIELD_TO_BIND = {
    "po_number": "po_number",
    "grn_number": "sc_grn_number",
    "description": "line_desc",
    "hs_code": "hs_code",
    "uom": "uom",
    "quantity": "quantity",
    "rate": "unit_price",
    "amount": "value_excl_tax",
    "tax_rate": "tax_rate",
    "sales_tax": "sales_tax",
    "amount_incl_tax": "value_incl_tax",
}

NUMBER_FIELDS = ["subtotal", "tax", "total_due", "sales_tax_rate", "discount", "further_tax", "total_quantity",
                 "quantity", "rate", "amount", "tax_rate", "sales_tax", "amount_incl_tax"]
DATE_FIELDS = ["invoice_date"]

HEADER_TEXT_LIMITS = {
    "vendor_name": ("Supplier name", 240),
    "supplier_ntn": ("NTN", 20),
    "supplier_strn": ("STRN", 30),
    "supplier_address": ("Address", 500),
    "invoice_number": ("Invoice number", 50),
    "fbr_invoice_number": ("FBR invoice number", 100),
    "po_number": ("PO number", 50),
    "currency": ("Currency", 15),
}
LINE_TEXT_LIMITS = {
    "po_number": ("PO number", 50),
    "grn_number": ("GRN number", 30),
    "description": ("Description", 500),
    "hs_code": ("HS Code", 12),
    "uom": ("UOM", 30),
}


# ---------- The button ----------


def post_invoice(document_id, page_number):
    with post_lock:
        return post_one_invoice(document_id, page_number)


def post_one_invoice(document_id, page_number):
    invoice = check_can_post(document_id, page_number)
    check_text_lengths(invoice["values"], invoice.get("line_items", []))

    try:
        header = make_header(document_id, page_number, invoice["values"])
        lines = make_lines(invoice.get("line_items", []), invoice.get("extracted_line_items", []), header)
    except (ValueError, InvalidOperation):
        raise ServiceError("A number or date in this invoice is not valid. Check the amounts, dates and line items.",
                           422, "INVALID_INVOICE_DATA")

    try:
        invoice_id = save_to_database(header, lines)
    except ServiceError as error:
        invoice_data_service.save_post_error(document_id, page_number, error.message)
        raise

    run_ntn_validation(invoice_id)

    logger.info("Document %s page %s posted: SC_ID %s, %d line(s)", document_id, page_number, invoice_id, len(lines))
    return invoice_data_service.mark_as_posted(document_id, page_number, invoice_id)


# ---------- Batch page: post an OK invoice (every card field is filled) ----------


def post_ok_invoice(document_id, page_number):
    invoice = invoice_data_service.get_invoice(document_id, page_number)
    if not document_metadata_service.is_complete(invoice):
        raise ServiceError("Fill in every field of this invoice before posting.", 400, "INVOICE_NOT_OK")
    if invoice["status"] != "saved":
        invoice_data_service.save_invoice(document_id, page_number, {}, "saved")
    return post_invoice(document_id, page_number)


# ---------- Step 1: may this invoice be posted? ----------


def check_can_post(document_id, page_number):
    if not oracle_db_service.is_configured():
        raise ServiceError("The database is not set up. Fill in the ORACLE_ values in .env.", 503, "ORACLE_NOT_CONFIGURED")
    invoice = invoice_data_service.get_invoice(document_id, page_number)
    if invoice_data_service.is_transferred(invoice):
        raise ServiceError("This invoice is already in the staging tables.", 409, "INVOICE_POSTED")
    if invoice["status"] != "saved":
        raise ServiceError("Save the invoice before posting it.", 409, "INVOICE_NOT_SAVED")
    return invoice


def check_text_lengths(values, line_items):
    for field, (label, limit) in HEADER_TEXT_LIMITS.items():
        text = str(values.get(field) or "").strip()
        if len(text) > limit:
            raise ServiceError(f"{label} is too long: {len(text)} characters, the most is {limit}.",
                               422, "TEXT_TOO_LONG")

    line_no = 0
    for item in line_items:
        line_no += 1
        for field, (label, limit) in LINE_TEXT_LIMITS.items():
            text = str(item.get(field) or "").strip()
            if len(text) > limit:
                raise ServiceError(f"{label} of line {line_no} is too long: {len(text)} characters, the most is {limit}.",
                                   422, "TEXT_TOO_LONG")


# ---------- Step 2: the header values ----------


def make_header(document_id, page_number, values):
    header = {}
    for field, bind in HEADER_FIELD_TO_BIND.items():
        header[bind] = to_oracle_value(field, values.get(field))

    if not header["currency_code"]:
        header["currency_code"] = "PKR"
    header["currency_code"] = header["currency_code"].upper()

    metadata = document_metadata_service.read_metadata(document_id)
    header["doc_id"] = document_id
    header["first_page"] = page_number
    header["last_page"] = page_number
    header["source_file"] = metadata["original_filename"][:260]

    header["org_id"] = login_value("org_id")
    header["resp_id"] = login_value("responsibility_id")
    header["user_id"] = login_value("user_id")
    header["login_id"] = NO_EBS_LOGIN
    header["match_type"] = login_value("match_type")

    ocr_result = ocr_service.get_page_result(document_id, page_number)
    ocr_file = ocr_service.ocr_result_path(document_id, page_number)
    header["ocr_confidence"] = round(ocr_service.average_score(ocr_result["lines"]), 4)
    header["ocr_dpi"] = ocr_result["dpi"]
    header["ocr_seconds_ago"] = max(0, round(time.time() - ocr_file.stat().st_mtime))
    return header


# ---------- Step 3: the line values ----------


def make_lines(line_items, extracted_items, header):
    lines = []
    line_no = 0
    for item in line_items:
        line_no += 1
        line = {"sc_id": None, "line_no": line_no}
        for field, bind in LINE_FIELD_TO_BIND.items():
            line[bind] = to_oracle_value(field, item.get(field))
        if not line["po_number"]:
            line["po_number"] = po_for_line(header["po_number"], line_no)
        line["line_source"] = find_line_source(item, line_no, extracted_items)
        line["source_page"] = header["first_page"]
        line["user_id"] = header["user_id"]
        line["login_id"] = header["login_id"]
        lines.append(line)
    return lines


def po_for_line(header_po, line_no):
    po_numbers = (header_po or "").replace(",", " ").split()
    if len(po_numbers) == 1:
        return po_numbers[0]
    if line_no <= len(po_numbers):
        return po_numbers[line_no - 1]
    return None


def find_line_source(item, line_no, extracted_items):
    for extracted_item in extracted_items:
        if is_same_line(item, extracted_item):
            return "OCR"
    if line_no <= len(extracted_items):
        return "EDITED"
    return "ADDED"


def is_same_line(item, extracted_item):
    for field in LINE_FIELD_TO_BIND:
        if str(item.get(field) or "").strip() != str(extracted_item.get(field) or "").strip():
            return False
    return True


def to_oracle_value(field, text):
    text = str(text or "").strip()
    if text == "":
        return None
    if field in NUMBER_FIELDS:
        return Decimal(text.replace(",", ""))
    if field in DATE_FIELDS:
        return date.fromisoformat(text)
    return text


# ---------- Step 4: save in Oracle - all rows or none ----------


def save_to_database(header, lines):
    with oracle_db_service.get_connection() as connection:
        cursor = connection.cursor()
        try:
            new_sc_id = cursor.var(int)
            header["new_sc_id"] = new_sc_id
            cursor.execute(INSERT_HEADER_SQL.format(owner=table_owner()), header)
            invoice_id = int(new_sc_id.getvalue()[0])

            for line in lines:
                line["sc_id"] = invoice_id
            if lines:
                cursor.executemany(INSERT_LINE_SQL.format(owner=table_owner()), lines)

            connection.commit()
            return invoice_id

        except oracledb.IntegrityError as error:
            connection.rollback()
            logger.warning("Oracle refused the invoice: %s", error)
            if "ORA-00001" not in str(error):
                raise ServiceError("The database refused this invoice.", 500, "ORACLE_WRITE_FAILED") from error
            raise ServiceError("This invoice is already in the database.", 409, "ALREADY_IN_DATABASE") from error
        except oracledb.Error as error:
            connection.rollback()
            logger.error("Oracle write failed: %s", error)
            raise ServiceError("Writing to the database failed.", 500, "ORACLE_WRITE_FAILED") from error


def run_ntn_validation(invoice_id):
    try:
        with oracle_db_service.get_connection() as connection:
            cursor = connection.cursor()
            updated_rows = cursor.callfunc(VALIDATE_NTN_FUNCTION, int, [invoice_id])
            logger.info("NTN check for SC_ID %s updated %s row(s)", invoice_id, updated_rows)
            return updated_rows
    except oracledb.Error as error:
        logger.warning("NTN check for SC_ID %s failed: %s", invoice_id, error)
        return None


def table_owner():
    if config.ORACLE_SCHEMA:
        return config.ORACLE_SCHEMA + "."
    return ""
