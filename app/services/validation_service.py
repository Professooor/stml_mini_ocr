import logging
from datetime import datetime
from decimal import Decimal, InvalidOperation

import oracledb

from app.current_login import login_value
from app.errors import ServiceError
from app.services import oracle_db_service
from app.services.invoice_posting_service import NO_EBS_LOGIN, table_owner

logger = logging.getLogger(__name__)


# ---------- 1. The EBS status of a sent invoice ----------

EBS_STATUS_COLUMN = """
    CASE
        WHEN NVL (EBS_TRANSFER_FLAG, 'N') <> 'Y' THEN NULL
        WHEN EXISTS (SELECT 1 FROM APPS.AP_INVOICES_ALL A
                      WHERE A.VENDOR_ID   = AP_INV_SCAN_H.VENDOR_ID
                        AND A.INVOICE_NUM = AP_INV_SCAN_H.INVOICE_NUM
                        AND A.ORG_ID      = AP_INV_SCAN_H.ORG_ID) THEN 'SUCCESS'
        WHEN EXISTS (SELECT 1 FROM APPS.AP_INVOICES_INTERFACE I
                      WHERE I.INVOICE_ID = AP_INV_SCAN_H.EBS_INTERFACE_ID
                        AND I.STATUS     = 'REJECTED') THEN 'REJECTED'
        WHEN EXISTS (SELECT 1 FROM APPS.FND_CONCURRENT_REQUESTS CR
                      WHERE CR.REQUEST_ID  = AP_INV_SCAN_H.EBS_REQUEST_ID
                        AND CR.PHASE_CODE  = 'C'
                        AND CR.STATUS_CODE IN ('E', 'X', 'D')) THEN 'FAILED'
        ELSE 'PROCESSING'
    END                  AS ebs_status"""


# ---------- 2. Read the scanned invoices ----------

HEADER_COLUMNS = """
    SC_ID                AS sc_id,
    BATCH_NAME           AS ebs_batch_name,
    SC_VENDOR_NAME       AS sc_vendor_name,
    VENDOR_NAME          AS ebs_vendor_name,
    VENDOR_ID            AS ebs_vendor_id,
    SC_NTN              AS sc_ntn,
    NTN                  AS ebs_ntn,
    SC_STRN              AS sc_strn,
    SC_ADDRESS           AS sc_address,
    VENDOR_SITE_CODE     AS ebs_vendor_site_code,
    SC_INVOICE_NO        AS sc_invoice_no,
    INVOICE_NUM          AS ebs_invoice_num,
    TO_CHAR(SC_INVOICE_DATE, 'DD-MON-YYYY', 'NLS_DATE_LANGUAGE=ENGLISH') AS sc_invoice_date,
    TO_CHAR(INVOICE_DATE, 'DD-MON-YYYY', 'NLS_DATE_LANGUAGE=ENGLISH') AS ebs_invoice_date,
    SC_FBR_INVOICE_NO    AS sc_fbr_invoice_no,
    SC_PO_NUMBER         AS sc_po_number,
    PO_NUMBER            AS ebs_po_number,
    SC_CURRENCY_CODE     AS sc_currency_code,
    SC_VALUE_EXCL_TAX    AS sc_value_excl_tax,
    SC_SALES_TAX         AS sc_sales_tax,
    SC_VALUE_INCL_TAX    AS sc_value_incl_tax,
    INVOICE_AMOUNT       AS ebs_invoice_amount,
    SC_TAX_RATE          AS sc_tax_rate,
    SC_DISCOUNT_AMOUNT   AS sc_discount_amount,
    SC_FURTHER_TAX       AS sc_further_tax,
    SC_QUANTITY          AS sc_quantity,
    STRN                 AS ebs_strn,
    FBR_INVOICE_NO       AS ebs_fbr_invoice_no,
    CURRENCY_CODE        AS ebs_currency_code,
    EBS_TRANSFER_FLAG    AS ebs_transfer_flag,
    EBS_REQUEST_ID       AS ebs_request_id,""" + EBS_STATUS_COLUMN


LIST_SQL = "SELECT" + HEADER_COLUMNS + """
  FROM {owner}AP_INV_SCAN_H
 WHERE ORG_ID = :org_id
   AND MATCH_TYPE = :match_type
 ORDER BY SC_ID DESC"""


def list_invoices():
    return read_rows(LIST_SQL, {"org_id": login_value("org_id"), "match_type": login_value("match_type")})


HEADER_SQL = "SELECT" + HEADER_COLUMNS + """
  FROM {owner}AP_INV_SCAN_H
 WHERE SC_ID = :sc_id
   AND ORG_ID = :org_id
   AND MATCH_TYPE = :match_type"""


LINES_SQL = """
SELECT
    SC_LINE_NO           AS sc_line_no,
    SC_PO_NUMBER         AS sc_po_number,
    PO_NUMBER            AS ebs_po_number,
    PO_LINE_NUMBER       AS ebs_po_line_number,
    PO_HEADER_ID         AS ebs_po_header_id,
    PO_LINE_ID           AS ebs_po_line_id,
    INVENTORY_ITEM_ID    AS ebs_inventory_item_id,
    SC_DESC              AS sc_desc,
    SC_HS_CODE           AS sc_hs_code,
    SC_UOM               AS sc_uom,
    PO_UOM               AS ebs_po_uom,
    SC_GRN_NUMBER        AS sc_grn_number,
    GRN_NUMBER           AS ebs_grn_number,
    GRN_QUANTITY         AS ebs_grn_quantity,
    DELIVERED_QUANTITY   AS ebs_delivered_quantity,
    BILLED_QUANTITY      AS ebs_billed_quantity,
    BILLED_QUANTITY      AS ebs_billed_quantity,
    SC_QUANTITY          AS sc_quantity,
    SC_UNIT_PRICE        AS sc_unit_price,
    SC_VALUE_EXCL_TAX    AS sc_value_excl_tax,
    SC_TAX_RATE          AS sc_tax_rate,
    SC_SALES_TAX         AS sc_sales_tax,
    SC_VALUE_INCL_TAX    AS sc_value_incl_tax,
    NVL (INV_QUANTITY, SC_QUANTITY)            AS ebs_inv_quantity,
    NVL (PO_UNIT_PRICE, SC_UNIT_PRICE)         AS ebs_po_unit_price,
    NVL (VALUE_EXCL_TAX, SC_VALUE_EXCL_TAX)    AS ebs_value_excl_tax,
    NVL (TAX_RATE, SC_TAX_RATE)                AS ebs_tax_rate,
    NVL (SALES_TAX, SC_SALES_TAX)              AS ebs_sales_tax,
    NVL (VALUE_INCL_TAX, SC_VALUE_INCL_TAX)    AS ebs_value_incl_tax,
    PO_LINE_LOCATION_ID  AS ebs_po_line_location_id,
    RCV_TRANSACTION_ID   AS ebs_rcv_transaction_id
  FROM {owner}AP_INV_SCAN_L
 WHERE SC_ID = :sc_id
 ORDER BY SC_LINE_NO"""


def get_invoice(sc_id):
    values = {"sc_id": sc_id, "org_id": login_value("org_id"), "match_type": login_value("match_type")}
    headers = read_rows(HEADER_SQL, values)
    if len(headers) == 0:
        raise ServiceError("Invoice not found.", 404, "INVOICE_NOT_FOUND")
    invoice = headers[0]
    invoice["lines"] = read_rows(LINES_SQL, {"sc_id": sc_id})
    return invoice


# ---------- 3. The Oracle EBS lists ----------

BATCHES_SQL = """
SELECT
    BH.BATCH_ID          AS batch_id,
    BH.BATCH_NAME        AS batch_name
  FROM APPS.AP_BATCHES_ALL BH
 WHERE BH.BATCH_DATE >= TO_DATE('01-01-2026', 'DD-MM-YYYY')
   AND BH.ORG_ID = :org_id
 ORDER BY BH.BATCH_NAME"""


def list_batches():
    return read_rows(BATCHES_SQL, {"org_id": login_value("org_id")})


SUPPLIERS_SQL = """
SELECT
    PV.VENDOR_ID              AS vendor_id,
    PV.PARTY_ID               AS party_id,
    PV.VENDOR_NAME            AS vendor_name,
    PV.NUM_1099               AS ntn,
    PV.VAT_REGISTRATION_NUM   AS strn
  FROM APPS.PO_VENDORS PV
 WHERE PV.ENABLED_FLAG = 'Y'
   AND PV.END_DATE_ACTIVE IS NULL
   AND PV.VENDOR_ID IN (SELECT DISTINCT VS.VENDOR_ID
                          FROM APPS.PO_VENDOR_SITES_ALL VS
                         WHERE VS.ORG_ID = :org_id
                           AND VS.INACTIVE_DATE IS NULL)
 ORDER BY PV.VENDOR_NAME"""


def list_suppliers():
    return read_rows(SUPPLIERS_SQL, {"org_id": login_value("org_id")})


SITE_SQL = """
SELECT
    VS.VENDOR_SITE_ID         AS vendor_site_id,
    VS.VENDOR_SITE_CODE       AS vendor_site_code,
    VS.PARTY_SITE_ID          AS party_site_id,
    VS.ADDRESS_LINE1          AS address_line1
  FROM APPS.PO_VENDOR_SITES_ALL VS
 WHERE VS.ORG_ID = :org_id
   AND VS.VENDOR_ID = :vendor_id
   AND VS.INACTIVE_DATE IS NULL
 ORDER BY VS.VENDOR_SITE_CODE"""


def list_sites(vendor_id):
    return read_rows(SITE_SQL, {"org_id": login_value("org_id"), "vendor_id": vendor_id})


CURRENCIES_SQL = """
SELECT
    FC.CURRENCY_CODE          AS currency_code
  FROM APPS.FND_CURRENCIES_VL FC
 WHERE FC.ENABLED_FLAG = 'Y'
   AND FC.CURRENCY_FLAG = 'Y'
   AND NVL(FC.START_DATE_ACTIVE, SYSDATE) <= SYSDATE
   AND NVL(FC.END_DATE_ACTIVE, SYSDATE) >= SYSDATE
 ORDER BY FC.CURRENCY_CODE"""


def list_currencies():
    return read_rows(CURRENCIES_SQL, {})


FIND_POSTED_SQL = """
SELECT
    AI.INVOICE_ID             AS invoice_id,
    AI.GLOBAL_ATTRIBUTE20     AS sc_id
  FROM APPS.AP_INVOICES_ALL AI
 WHERE AI.INVOICE_NUM = :invoice_num
   AND AI.VENDOR_ID   = :vendor_id
   AND AI.ORG_ID      = :org_id
   AND ROWNUM = 1"""


def find_posted_invoice(vendor_id, invoice_num):
    """(10, '329') -> {'invoice_id': 123456, 'sc_id': '20'} (sc_id = the scan that posted it, may be None).
    Not in EBS -> {'invoice_id': None, 'sc_id': None}"""
    values = {"invoice_num": invoice_num, "vendor_id": vendor_id, "org_id": login_value("org_id")}
    rows = read_rows(FIND_POSTED_SQL, values)
    if len(rows) == 0:
        return {"invoice_id": None, "sc_id": None}
    return rows[0]


def refuse_if_posted(vendor_id, invoice_num):
    """The server side of the red 'Duplicate invoice': Save and Post are refused, not only greyed out."""
    if vendor_id is None or not invoice_num:
        return
    found = find_posted_invoice(vendor_id, invoice_num)
    if found["invoice_id"] is not None:
        raise ServiceError("Invoice " + invoice_num + " is already posted in EBS (INVOICE_ID "
                           + str(found["invoice_id"]) + ").", 409, "INVOICE_ALREADY_POSTED")


POS_SQL = """
SELECT
    PHA.SEGMENT1              AS po_number,
    PHA.PO_HEADER_ID          AS po_header_id
  FROM APPS.PO_HEADERS_ALL PHA
 WHERE PHA.ORG_ID         = :org_id
   AND PHA.VENDOR_ID      = :vendor_id
   AND PHA.VENDOR_SITE_ID = :vendor_site_id
 ORDER BY PHA.SEGMENT1"""


def list_pos(vendor_id, vendor_site_id):
    values = {"org_id": login_value("org_id"), "vendor_id": vendor_id, "vendor_site_id": vendor_site_id}
    return read_rows(POS_SQL, values)


PO_LINES_SQL = """
SELECT
    PL.LINE_NUM               AS po_line_number,
    CASE WHEN MSI.INVENTORY_ITEM_ID IS NULL THEN NULL
         ELSE MSI.SEGMENT1 || '-' || MSI.SEGMENT2 || '-' || MSI.SEGMENT3
    END                       AS item_code,
    MSI.DESCRIPTION           AS item_description,
    PL.UNIT_MEAS_LOOKUP_CODE  AS po_uom,
    PL.UNIT_PRICE             AS po_unit_price,
    PL.QUANTITY               AS po_quantity,
    PL.PO_LINE_ID             AS po_line_id,
    PL.ITEM_ID                AS inventory_item_id
  FROM APPS.PO_LINES_ALL PL,
       APPS.MTL_SYSTEM_ITEMS_KFV MSI
 WHERE PL.ORG_ID                  = :org_id
   AND PL.PO_HEADER_ID            = :po_header_id
   AND MSI.INVENTORY_ITEM_ID (+)  = PL.ITEM_ID
   AND MSI.ORGANIZATION_ID (+)    = :org_id
 ORDER BY PL.LINE_NUM"""


def list_po_lines(po_header_id):
    return read_rows(PO_LINES_SQL, {"org_id": login_value("org_id"), "po_header_id": po_header_id})


GRNS_SQL = """
SELECT
    RSH.RECEIPT_NUM           AS grn_number,
    TO_CHAR(MIN(CASE WHEN RT.TRANSACTION_TYPE = 'RECEIVE' THEN RT.TRANSACTION_DATE END),
            'DD-MON-YYYY', 'NLS_DATE_LANGUAGE=ENGLISH') AS grn_date,
    SUM(NVL(CASE RT.TRANSACTION_TYPE
                WHEN 'RETURN TO VENDOR' THEN RT.QUANTITY * -1
                WHEN 'RECEIVE'          THEN RT.QUANTITY
            END, 0))          AS grn_quantity,
    SUM(NVL(CASE WHEN RT.TRANSACTION_TYPE = 'RECEIVE' THEN RT.QUANTITY_BILLED END, 0)) AS billed_quantity,
    SUM(NVL(CASE RT.TRANSACTION_TYPE
                WHEN 'RETURN TO RECEIVING' THEN RT.QUANTITY * -1
                WHEN 'DELIVER'             THEN RT.QUANTITY
            END, 0))          AS delivered_quantity,
    RT.UNIT_OF_MEASURE        AS grn_uom,
    MIN(CASE WHEN RT.TRANSACTION_TYPE = 'RECEIVE' THEN RT.TRANSACTION_ID END) AS rcv_transaction_id,
    RT.PO_LINE_LOCATION_ID    AS po_line_location_id
  FROM APPS.RCV_TRANSACTIONS     RT,
       APPS.RCV_SHIPMENT_HEADERS RSH
 WHERE RT.PO_HEADER_ID       = :po_header_id
   AND RT.PO_LINE_ID         = :po_line_id
   AND RT.SHIPMENT_HEADER_ID = RSH.SHIPMENT_HEADER_ID
 GROUP BY RSH.RECEIPT_NUM,
          RT.UNIT_OF_MEASURE,
          RT.PO_LINE_LOCATION_ID
HAVING MIN(CASE WHEN RT.TRANSACTION_TYPE = 'RECEIVE' THEN RT.TRANSACTION_ID END) IS NOT NULL
 ORDER BY RSH.RECEIPT_NUM"""


def list_grns(po_header_id, po_line_id):
    return read_rows(GRNS_SQL, {"po_header_id": po_header_id, "po_line_id": po_line_id})


FIND_GRN_SQL = """
SELECT DISTINCT
    RT.PO_LINE_ID             AS po_line_id,
    RSH.RECEIPT_NUM           AS grn_number
  FROM APPS.RCV_TRANSACTIONS RT,
       APPS.RCV_SHIPMENT_HEADERS RSH
 WHERE RT.PO_HEADER_ID       = :po_header_id
   AND RT.TRANSACTION_TYPE   = 'RECEIVE'
   AND RT.SHIPMENT_HEADER_ID = RSH.SHIPMENT_HEADER_ID
   AND RSH.RECEIPT_NUM       = :receipt_num"""


def find_grn(po_header_id, receipt_num):
    return read_rows(FIND_GRN_SQL, {"po_header_id": po_header_id, "receipt_num": receipt_num})


# ---------- 4. Save Validation ----------

SAVE_SQL = """
UPDATE {owner}AP_INV_SCAN_H
   SET BATCH_ID          = :batch_id,
       BATCH_NAME        = :batch_name,
       VENDOR_NAME       = :vendor_name,
       VENDOR_ID         = :vendor_id,
       PARTY_ID          = :party_id,
       NTN               = :ntn,
       VENDOR_SITE_CODE  = :vendor_site_code,
       VENDOR_SITE_ID    = :vendor_site_id,
       PARTY_SITE_ID     = :party_site_id,
       LAST_UPDATED_BY   = :user_id,
       LAST_UPDATE_DATE  = SYSDATE,
       LAST_UPDATE_LOGIN = :login_id,
       STRN              = :strn,
       CURRENCY_CODE     = :currency_code,
       INVOICE_NUM       = NVL (:invoice_num, NVL (INVOICE_NUM, SC_INVOICE_NO)),
       INVOICE_DATE      = NVL (TO_DATE (:invoice_date, 'DD-MON-YYYY', 'NLS_DATE_LANGUAGE=ENGLISH'),
                                NVL (INVOICE_DATE, SC_INVOICE_DATE)),
       FBR_INVOICE_NO    = :fbr_invoice_no
 WHERE SC_ID = :sc_id
   AND ORG_ID = :org_id
   AND NVL (EBS_TRANSFER_FLAG, 'N') <> 'Y'"""


SAVE_LINE_SQL = """
UPDATE {owner}AP_INV_SCAN_L
   SET PO_NUMBER           = :po_number,
       PO_LINE_NUMBER      = :po_line_number,
       PO_HEADER_ID        = :po_header_id,
       PO_LINE_ID          = :po_line_id,
       INVENTORY_ITEM_ID   = :inventory_item_id,
       PO_UOM              = :po_uom,
       GRN_NUMBER          = :grn_number,
       GRN_QUANTITY        = :grn_quantity,
       DELIVERED_QUANTITY  = :delivered_quantity,
       BILLED_QUANTITY     = :billed_quantity,
       BILLED_QUANTITY = :billed_quantity,
       INV_QUANTITY        = :inv_quantity,
       PO_UNIT_PRICE       = :po_unit_price,
       VALUE_EXCL_TAX      = :value_excl_tax,
       TAX_RATE            = :tax_rate,
       SALES_TAX           = :sales_tax,
       VALUE_INCL_TAX      = :value_incl_tax,
       LAST_UPDATED_BY     = :user_id,
       LAST_UPDATE_DATE    = SYSDATE,
       LAST_UPDATE_LOGIN   = :login_id,
       PO_LINE_LOCATION_ID = :po_line_location_id,
       RCV_TRANSACTION_ID  = :rcv_transaction_id
 WHERE SC_ID = :sc_id
   AND SC_LINE_NO = :sc_line_no"""


def save_invoice(sc_id, batch_name, vendor_name, site_code, currency_code, lines=None, typed=None):
    # typed = what the user wrote by hand in the EBS column: ntn, strn, invoice_num, invoice_date, fbr_invoice_no
    typed = typed or {}
    supplier = find_supplier(vendor_name)
    site = find_site(supplier["vendor_id"], site_code)
    header = {
        "sc_id": sc_id,
        "org_id": login_value("org_id"),
        "batch_id": find_batch_id(batch_name),
        "batch_name": batch_name or None,
        "vendor_id": supplier["vendor_id"],
        "party_id": supplier["party_id"],
        "currency_code": check_currency(currency_code),
        "vendor_name": supplier["vendor_name"],
        "ntn": typed.get("ntn") or supplier["ntn"],
        "strn": typed.get("strn") or supplier["strn"],
        "invoice_num": typed.get("invoice_num") or None,
        "invoice_date": check_invoice_date(typed.get("invoice_date")),
        "fbr_invoice_no": typed.get("fbr_invoice_no") or None,
        "vendor_site_id": site["vendor_site_id"],
        "vendor_site_code": site["vendor_site_code"],
        "party_site_id": site["party_site_id"],
        "user_id": login_value("user_id"),
        "login_id": NO_EBS_LOGIN,
    }

    pos = []
    if supplier["vendor_id"] is not None and site["vendor_site_id"] is not None:
        pos = list_pos(supplier["vendor_id"], site["vendor_site_id"])
    po_lines_of_po = {}
    grns_of_po_line = {}
    rows = [(SAVE_SQL, header)]
    for line in lines or []:
        rows.append((SAVE_LINE_SQL, check_line(sc_id, line, pos, po_lines_of_po, grns_of_po_line)))

    current = get_invoice(sc_id)
    if is_transferred(current):
        raise ServiceError("This invoice was posted to EBS. It cannot be changed any more.", 409, "INVOICE_TRANSFERRED")
    invoice_num = typed.get("invoice_num") or current.get("ebs_invoice_num") or current.get("sc_invoice_no")
    refuse_if_posted(supplier["vendor_id"], invoice_num)
    write_rows(rows)
    return get_invoice(sc_id)


def find_supplier(vendor_name):
    if vendor_name == "":
        return {"vendor_id": None, "party_id": None, "vendor_name": None, "ntn": None, "strn": None}
    for supplier in list_suppliers():
        if supplier["vendor_name"] == vendor_name:
            return supplier
    raise ServiceError("Select a supplier from the list.", 422, "SUPPLIER_NOT_FOUND")


def find_site(vendor_id, site_code):
    empty_site = {"vendor_site_id": None, "vendor_site_code": None, "party_site_id": None}
    if vendor_id is None:
        if site_code != "":
            raise ServiceError("Select a supplier before its site.", 422, "SITE_WITHOUT_SUPPLIER")
        return empty_site
    sites = list_sites(vendor_id)
    if site_code == "" and len(sites) == 0:
        return empty_site
    for site in sites:
        if site["vendor_site_code"] == site_code:
            return site
    raise ServiceError("Select a site from the list.", 422, "SITE_NOT_FOUND")


def find_batch_id(batch_name):
    if batch_name == "":
        return None
    for batch in list_batches():
        if batch["batch_name"] == batch_name:
            return batch["batch_id"]
    raise ServiceError("Select a batch from the list.", 422, "BATCH_NOT_FOUND")


def check_invoice_date(text):
    """'19-jun-2026' -> '19-JUN-2026'. Empty -> None (the scanned date is kept)."""
    text = (text or "").strip()
    if text == "":
        return None
    try:
        datetime.strptime(text, "%d-%b-%Y")
    except ValueError:
        raise ServiceError("EBS Invoice Date must look like 19-JUN-2026.", 422, "INVALID_DATE")
    return text.upper()


def check_currency(currency_code):
    if currency_code == "":
        return None
    for currency in list_currencies():
        if currency["currency_code"] == currency_code:
            return currency_code
    raise ServiceError("Select a currency from the list.", 422, "CURRENCY_NOT_FOUND")


EDIT_NUMBERS = [
    ("inv_quantity", "EBS Quantity"),
    ("po_unit_price", "EBS Rate"),
    ("value_excl_tax", "EBS Value excl. Tax"),
    ("tax_rate", "EBS Tax %"),
    ("sales_tax", "EBS Sales Tax"),
    ("value_incl_tax", "EBS Value incl. Tax"),
]


def check_line(sc_id, line, pos, po_lines_of_po, grns_of_po_line):
    values = {
        "sc_id": sc_id, "sc_line_no": line["sc_line_no"],
        "po_number": None, "po_header_id": None, "po_line_id": None, "po_line_number": None,
        "inventory_item_id": None, "po_uom": None,
        "grn_number": None, "grn_quantity": None, "delivered_quantity": None, "billed_quantity": None, "rcv_transaction_id": None, "po_line_location_id": None,
        "user_id": login_value("user_id"), "login_id": NO_EBS_LOGIN,
    }
    for key, label in EDIT_NUMBERS:
        values[key] = read_number(line, key, label)

    po_header_id = line.get("po_header_id")
    if po_header_id is None:
        return values
    po = find_po(pos, po_header_id)
    values["po_number"] = po["po_number"]
    values["po_header_id"] = po["po_header_id"]

    po_line_id = line.get("po_line_id")
    if po_line_id is None:
        return values
    if po_header_id not in po_lines_of_po:
        po_lines_of_po[po_header_id] = list_po_lines(po_header_id)
    po_line = find_po_line(po_lines_of_po[po_header_id], po_line_id)
    values["po_line_id"] = po_line["po_line_id"]
    values["po_line_number"] = po_line["po_line_number"]
    values["inventory_item_id"] = po_line["inventory_item_id"]
    values["po_uom"] = po_line["po_uom"]

    rcv_transaction_id = line.get("rcv_transaction_id")
    if rcv_transaction_id is None:
        return values
    if po_line_id not in grns_of_po_line:
        grns_of_po_line[po_line_id] = list_grns(po_header_id, po_line_id)
    grn = find_grn(grns_of_po_line[po_line_id], rcv_transaction_id)
    values["grn_number"] = grn["grn_number"]
    values["grn_quantity"] = grn["grn_quantity"]
    values["delivered_quantity"] = grn["delivered_quantity"]
    values["billed_quantity"] = grn["billed_quantity"]
    values["rcv_transaction_id"] = grn["rcv_transaction_id"]
    values["po_line_location_id"] = grn["po_line_location_id"]
    return values


def read_number(line, key, label):
    value = line.get(key)
    if value is None or str(value).strip() == "":
        return None
    text = str(value).replace(",", "").strip()
    message = label + " on line " + str(line.get("sc_line_no")) + " must be a number, not '" + str(value) + "'."
    try:
        number = Decimal(text)
    except InvalidOperation:
        raise ServiceError(message, 422, "NOT_A_NUMBER")
    if not number.is_finite():
        raise ServiceError(message, 422, "NOT_A_NUMBER")
    return number


def find_po(pos, po_header_id):
    for po in pos:
        if po["po_header_id"] == po_header_id:
            return po
    raise ServiceError("Select a PO from the list. It must be a PO of the chosen supplier and site.",
                       422, "PO_NOT_FOUND")


def find_po_line(po_lines, po_line_id):
    for po_line in po_lines:
        if po_line["po_line_id"] == po_line_id:
            return po_line
    raise ServiceError("Select a PO line from the list of the chosen PO.", 422, "PO_LINE_NOT_FOUND")


def find_grn(grns, rcv_transaction_id):
    for grn in grns:
        if grn["rcv_transaction_id"] == rcv_transaction_id:
            return grn
    raise ServiceError("Select a GRN from the list of the chosen PO line.", 422, "GRN_NOT_FOUND")


# ---------- 5. Transfer to EBS ----------

TRANSFER_PROCEDURE = "APPS.AP_INV_SCAN_POST"


def transfer_invoice(sc_id):
    invoice = get_invoice(sc_id)
    if is_transferred(invoice):
        raise ServiceError("This invoice was already posted to EBS.", 409, "INVOICE_TRANSFERRED")
    refuse_if_posted(invoice.get("ebs_vendor_id"), invoice.get("ebs_invoice_num") or invoice.get("sc_invoice_no"))
    call_transfer_procedure(sc_id, login_value("user_id"))
    invoice = get_invoice(sc_id)
    logger.info("Invoice SC_ID %s posted to EBS by user %s, request %s",
                sc_id, login_value("user_id"), invoice.get("ebs_request_id"))
    return invoice


def is_transferred(invoice):
    return invoice.get("ebs_transfer_flag") == "Y"


def call_transfer_procedure(sc_id, user_id):
    try:
        with oracle_db_service.get_connection() as connection:
            cursor = connection.cursor()
            cursor.callproc(TRANSFER_PROCEDURE, [sc_id, user_id])
    except oracledb.Error as error:
        message = procedure_message(str(error))
        if message != "":
            logger.warning("Transfer to EBS of SC_ID %s refused: %s", sc_id, message)
            raise ServiceError(message, 422, "TRANSFER_REFUSED") from error
        logger.error("Transfer to EBS of SC_ID %s failed: %s", sc_id, error)
        raise ServiceError("Could not send the invoice to EBS.", 503, "TRANSFER_FAILED") from error


def procedure_message(error_text):
    first_line = error_text.strip().split("\n")[0]
    if first_line.startswith("ORA-20") and ": " in first_line:
        return first_line.split(": ", 1)[1].strip()
    return ""


# ---------- 6. Database helpers ----------


def read_rows(sql, values):
    try:
        with oracle_db_service.get_connection() as connection:
            cursor = connection.cursor()
            cursor.execute(sql.format(owner=table_owner()), values)
            names = [column[0].lower() for column in cursor.description]
            rows = []
            for row in cursor.fetchall():
                rows.append(dict(zip(names, row)))
            return rows
    except oracledb.Error as error:
        logger.error("Reading the staging tables failed: %s", error)
        raise ServiceError("Could not read the staging tables.", 503, "STAGING_READ_FAILED") from error


def write_rows(rows):
    try:
        with oracle_db_service.get_connection() as connection:
            cursor = connection.cursor()
            for sql, values in rows:
                cursor.execute(sql.format(owner=table_owner()), values)
                if cursor.rowcount == 0:
                    raise ServiceError("Not saved: the invoice was not found, or it was just posted to EBS.",
                                       404, "INVOICE_NOT_FOUND")
            connection.commit()
    except oracledb.Error as error:
        logger.error("Saving the invoice failed: %s", error)
        raise ServiceError("Could not save the invoice.", 503, "MATCHING_SAVE_FAILED") from error
