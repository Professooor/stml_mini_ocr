"""The "Post to database" button: save one invoice in Oracle.

The header fields go in one row of XXDA_INVOICE_HEADERS.
The line fields go in one row of XXDA_INVOICE_LINES for every line item.
(These tables are the original project's schema. The app only adds rows; it never changes the tables.)

The steps, in the order of this file:
    Step 1  check_can_post()     Is the database set up? Is the invoice "saved"?
    Step 2  make_header()        the 18 header fields -> the values for INSERT_HEADER_SQL
    Step 3  make_lines()         the 9 line fields    -> the values for INSERT_LINE_SQL (one set per line)
    Step 4  save_to_database()   connect, INSERT the header, INSERT the lines, COMMIT
    Step 5  mark_as_posted()      remember "posted" in invoice_data.json (or save_post_error() when it failed)
"""
import logging
from datetime import date
from decimal import Decimal, InvalidOperation

import oracledb

from app import config
from app.errors import ServiceError
from app.services import document_metadata_service, invoice_data_service, oracle_db_service

logger = logging.getLogger(__name__)


# =====================================================================================
# The SQL, written the way you would write it in SQL Developer.
#   :seller_name, :grand_total ...  are "binds": the values are sent next to the SQL, never inside it.
#   {owner}  is empty, or "OWNER." when ORACLE_SCHEMA is set in .env.
# =====================================================================================

INSERT_HEADER_SQL = """
INSERT INTO {owner}XXDA_INVOICE_HEADERS (
    SELLER_NAME, SELLER_NTN, SELLER_STRN, SELLER_ADDRESS,
    SALE_INVOICE_NO, INVOICE_DATE, FBR_INVOICE_NO, PO_NUMBER, GATE_PASS_NO, CURRENCY_CODE,
    TOTAL_VALUE_EXCL_TAX, DISCOUNT_AMOUNT, TAX_RATE, TOTAL_SALES_TAX, TOTAL_FURTHER_TAX, GRAND_TOTAL,
    TOTAL_QUANTITY, AMOUNT_IN_WORDS,
    DOCUMENT_ID, DOCUMENT_REF, FIRST_PAGE, LAST_PAGE, POSTED_BY
) VALUES (
    :seller_name, :seller_ntn, :seller_strn, :seller_address,
    :sale_invoice_no, :invoice_date, :fbr_invoice_no, :po_number, :gate_pass_no, :currency_code,
    :total_value_excl_tax, :discount_amount, :tax_rate, :total_sales_tax, :total_further_tax, :grand_total,
    :total_quantity, :amount_in_words,
    :document_id, :document_ref, :first_page, :last_page, :posted_by
)
RETURNING INVOICE_ID INTO :new_invoice_id"""

INSERT_LINE_SQL = """
INSERT INTO {owner}XXDA_INVOICE_LINES (
    INVOICE_ID, LINE_NO,
    DESCRIPTION, HS_CODE, UOM, QUANTITY, UNIT_PRICE, VALUE_EXCL_TAX, TAX_RATE, SALES_TAX, TOTAL_VALUE
) VALUES (
    :invoice_id, :line_no,
    :description, :hs_code, :uom, :quantity, :unit_price, :value_excl_tax, :tax_rate, :sales_tax, :total_value
)"""


# =====================================================================================
# Which form field goes into which bind. Same order as the form.
# =====================================================================================

HEADER_FIELD_TO_BIND = {
    # Supplier
    "vendor_name": "seller_name",
    "supplier_ntn": "seller_ntn",
    "supplier_strn": "seller_strn",
    "supplier_address": "seller_address",
    # Invoice
    "invoice_number": "sale_invoice_no",
    "invoice_date": "invoice_date",
    "fbr_invoice_number": "fbr_invoice_no",
    "po_number": "po_number",
    "gate_pass_number": "gate_pass_no",
    "currency": "currency_code",
    # Amounts
    "subtotal": "total_value_excl_tax",
    "discount": "discount_amount",
    "sales_tax_rate": "tax_rate",
    "tax": "total_sales_tax",
    "further_tax": "total_further_tax",
    "total_due": "grand_total",
    "total_quantity": "total_quantity",
    "amount_in_words": "amount_in_words",
}

LINE_FIELD_TO_BIND = {
    "description": "description",
    "hs_code": "hs_code",
    "uom": "uom",
    "quantity": "quantity",
    "rate": "unit_price",
    "amount": "value_excl_tax",
    "tax_rate": "tax_rate",
    "sales_tax": "sales_tax",
    "amount_incl_tax": "total_value",
}

# Fields that Oracle stores as a NUMBER or a DATE. Every other field is text.
NUMBER_FIELDS = ["subtotal", "discount", "sales_tax_rate", "tax", "further_tax", "total_due", "total_quantity",
                 "quantity", "rate", "amount", "tax_rate", "sales_tax", "amount_incl_tax"]
DATE_FIELDS = ["invoice_date"]


# =====================================================================================
# The button
# =====================================================================================

def post_invoice(document_id, page_number):
    """Save the invoice of one page in Oracle. Return the invoice, now with status "posted"."""
    # Step 1: may it be posted?
    invoice = check_can_post(document_id, page_number)

    # Step 2 and 3: the values for the SQL (a wrong number or date stops here, before the database)
    try:
        header = make_header(document_id, page_number, invoice["values"])
        lines = make_lines(invoice.get("line_items", []))
    except (ValueError, InvalidOperation):
        raise ServiceError("A number or date in this invoice is not valid. Check the amounts, dates and line items.",
                           422, "INVALID_INVOICE_DATA")

    # Step 4: save in Oracle
    try:
        invoice_id = save_to_database(header, lines)
    except ServiceError as error:
        # Step 5 (failed): the invoice stays "saved" with the error, so the user can post it again.
        invoice_data_service.save_post_error(document_id, page_number, error.message)
        raise

    # Step 5 (worked): the invoice is now "posted" and can no longer be changed.
    logger.info("Document %s page %s posted: INVOICE_ID %s, %d line(s)", document_id, page_number, invoice_id, len(lines))
    return invoice_data_service.mark_as_posted(document_id, page_number, invoice_id)


# =====================================================================================
# Step 1: may this invoice be posted?
# =====================================================================================

def check_can_post(document_id, page_number):
    """Return the invoice when it can be posted; otherwise stop with a clear message."""
    if not oracle_db_service.is_configured():
        raise ServiceError("The database is not set up. Fill in the ORACLE_ values in .env.", 503, "ORACLE_NOT_CONFIGURED")
    invoice = invoice_data_service.get_invoice(document_id, page_number)
    if invoice["status"] == "posted":
        raise ServiceError("This invoice is already posted to the database.", 409, "INVOICE_POSTED")
    if invoice["status"] != "saved":
        raise ServiceError("Save the invoice before posting it.", 409, "INVOICE_NOT_SAVED")
    return invoice


# =====================================================================================
# Step 2: the header values
# =====================================================================================

def make_header(document_id, page_number, values):
    """{"seller_name": "ABC Traders", "grand_total": Decimal("1180.00"), ..., "posted_by": "..."}"""
    header = {}
    for field, bind in HEADER_FIELD_TO_BIND.items():
        header[bind] = to_oracle_value(field, values.get(field))

    if not header["currency_code"]:
        header["currency_code"] = "PKR"
    header["currency_code"] = header["currency_code"].upper()    # "pkr" -> "PKR"

    # Where the invoice came from, and who posted it.
    metadata = document_metadata_service.read_metadata(document_id)
    header["document_id"] = document_id
    header["document_ref"] = metadata.get("reference_no") or document_id    # e.g. DOC-2026-0002
    header["first_page"] = page_number                                    # one page = one invoice
    header["last_page"] = page_number
    header["posted_by"] = config.APP_USER_NAME
    return header


# =====================================================================================
# Step 3: the line values (one set per line item)
# =====================================================================================

def make_lines(line_items):
    """[{"line_no": 1, "description": "...", "quantity": Decimal("10"), ...}, ...]"""
    lines = []
    line_no = 0
    for item in line_items:
        line_no += 1
        line = {"invoice_id": None, "line_no": line_no}      # invoice_id is filled in step 4
        for field, bind in LINE_FIELD_TO_BIND.items():
            line[bind] = to_oracle_value(field, item.get(field))
        lines.append(line)
    return lines


def to_oracle_value(field, text):
    """Turn the text of the form into what Oracle stores.

    "12,500.00" -> Decimal("12500.00")   for a NUMBER column (Decimal keeps every digit exactly)
    "2026-07-13" -> date(2026, 7, 13)    for a DATE column
    ""           -> None                 (Oracle stores NULL)
    any other text stays text.
    """
    text = str(text or "").strip()
    if text == "":
        return None
    if field in NUMBER_FIELDS:
        return Decimal(text.replace(",", ""))
    if field in DATE_FIELDS:
        return date.fromisoformat(text)
    return text


# =====================================================================================
# Step 4: save in Oracle - all rows or none (one transaction)
# =====================================================================================

def save_to_database(header, lines):
    """INSERT the header and its lines, then COMMIT. Return the INVOICE_ID that Oracle gave the header."""
    with oracle_db_service.get_connection() as connection:
        cursor = connection.cursor()
        try:
            # 4a. The header row. Oracle makes the new INVOICE_ID and gives it back in :new_invoice_id.
            new_invoice_id = cursor.var(int)
            header["new_invoice_id"] = new_invoice_id
            cursor.execute(INSERT_HEADER_SQL.format(owner=table_owner()), header)
            invoice_id = int(new_invoice_id.getvalue()[0])

            # 4b. The line rows, all with that INVOICE_ID. executemany sends every line at once.
            for line in lines:
                line["invoice_id"] = invoice_id
            if lines:
                cursor.executemany(INSERT_LINE_SQL.format(owner=table_owner()), lines)

            # 4c. Everything worked: make it permanent.
            connection.commit()
            return invoice_id

        except oracledb.IntegrityError as error:
            connection.rollback()      # undo the header, so no half invoice stays behind
            logger.warning("Oracle refused the invoice: %s", error)
            raise ServiceError("This invoice is already in the database.", 409, "ALREADY_IN_DATABASE") from error
        except oracledb.Error as error:
            connection.rollback()      # undo everything of this invoice
            logger.error("Oracle write failed: %s", error)
            raise ServiceError("Writing to the database failed.", 500, "ORACLE_WRITE_FAILED") from error


def table_owner():
    """"" (the tables belong to ORACLE_USER), or "OWNER." when ORACLE_SCHEMA is set in .env."""
    if config.ORACLE_SCHEMA:
        return config.ORACLE_SCHEMA + "."
    return ""
