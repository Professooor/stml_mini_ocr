"""Reading fields and line items from OCR lines (no server, no OCR models needed)."""
from app.services import invoice_extraction_service as extraction
from conftest import BILL_PAGE, line


def test_dates_become_iso():
    assert extraction.normalize_date("13/07/2026") == "2026-07-13"
    assert extraction.normalize_date("July 08, 2026") == "2026-07-08"
    assert extraction.normalize_date("31-Jul-26") == "2026-07-31"
    assert extraction.normalize_date("31/02/2026") is None          # 31 February does not exist
    assert extraction.normalize_date("Reference No.") is None


def test_amounts_lose_commas_and_currency():
    assert extraction.normalize_amount("PKR 12,500.00") == "12500.00"
    assert extraction.normalize_amount("no number") is None


def test_header_fields():
    fields = extraction.extract_fields(BILL_PAGE)
    assert fields["vendor_name"] == "ABC TRADERS LIMITED"
    assert fields["supplier_address"] == "Plot 12, Industrial Area, Lahore"
    assert fields["supplier_ntn"] == "1234567-8"
    assert fields["invoice_number"] == "INV-1001"
    assert fields["invoice_date"] == "2026-07-13"
    assert fields["total_due"] == "1180.00"
    assert fields["currency"] == "PKR"
    assert set(fields) == set(extraction.HEADER_FIELDS)


def test_value_to_the_right_of_a_label():
    lines = [line("Invoice #:", 100, 100, 200, 130), line("BP-CI-0007", 300, 102, 420, 132)]
    assert extraction.extract_fields(lines)["invoice_number"] == "BP-CI-0007"


def test_line_items_from_the_table():
    items = extraction.extract_line_items(BILL_PAGE)
    assert len(items) == 1
    assert items[0]["description"] == "Printed Label"
    assert items[0]["quantity"] == "10"
    assert items[0]["rate"] == "100.00"
    assert items[0]["amount"] == "1000.00"
    assert set(items[0]) == set(extraction.LINE_FIELDS)


def test_page_without_a_table_has_no_line_items():
    assert extraction.extract_line_items([line("Thank you", 100, 100, 300, 130)]) == []


def test_the_next_label_is_not_a_value():
    # OCR missed the invoice number, so the line to the right is the date label: leave the field empty.
    lines = [line("Invoice #:", 100, 100, 200, 130), line("DATED: 22/07/2026", 300, 102, 520, 132)]
    assert extraction.extract_fields(lines)["invoice_number"] is None
    assert extraction.normalize_code("GST #: 1999-9999-999-99") is None
    assert extraction.normalize_code("NO:4265683-4") == "4265683-4"


def test_one_item_written_on_two_table_lines():
    lines = [
        line("Description", 100, 300, 260, 325), line("Qty", 400, 300, 450, 325),
        line("Rate", 520, 300, 580, 325), line("Amount", 650, 300, 750, 325), line("Total Incl", 800, 300, 920, 325),
        line("1 Sticker Label", 100, 340, 300, 365), line("5", 410, 340, 440, 365),
        line("100.00", 510, 340, 590, 365), line("500.00", 640, 340, 760, 365),
        line("Size 54mm x 34mm", 100, 380, 320, 405), line("590.00", 800, 380, 920, 405),
    ]
    items = extraction.extract_line_items(lines)
    assert len(items) == 1
    assert items[0]["description"] == "Sticker Label Size 54mm x 34mm"     # serial number dropped, lines joined
    assert items[0]["amount_incl_tax"] == "590.00"
    assert items[0]["sales_tax"] == "90.00"                              # incl. tax minus amount


def test_header_amounts_come_from_the_bills_total_row():
    # No "Value excl. Tax" label at the top: the header amounts are read from the bill's own TOTAL row,
    # never by adding up the line items.
    lines = [
        line("Description", 100, 300, 260, 325), line("Qty", 400, 300, 450, 325),
        line("Amount", 650, 300, 750, 325), line("Sales Tax", 800, 300, 900, 325), line("Total Incl", 950, 300, 1060, 325),
        line("Printed Label", 100, 340, 300, 365), line("10", 410, 340, 440, 365),
        line("1,000", 640, 340, 760, 365), line("180", 800, 340, 900, 365), line("1,180", 950, 340, 1060, 365),
        line("TOTAL:", 100, 400, 200, 425), line("10", 410, 400, 440, 425),
        line("1,000", 640, 400, 760, 425), line("180", 800, 400, 900, 425), line("1,180", 950, 400, 1060, 425),
    ]
    fields = extraction.extract_fields(lines)
    assert fields["subtotal"] == "1000"
    assert fields["tax"] == "180"
    assert fields["total_due"] == "1180"
    assert fields["total_quantity"] == "10"
    assert len(extraction.extract_line_items(lines)) == 1      # the TOTAL row is not a line item


def test_comma_read_instead_of_a_dot():
    item = {"quantity": "5.000", "rate": "2479.400", "amount": "12397000", "amount_incl_tax": "14628460"}
    extraction.fix_item(item)
    assert item["amount"] == "12397.00"
    assert item["amount_incl_tax"] == "14628.46"


def test_value_whose_box_touches_the_label():
    # OCR boxes overlap a little: 'Invoice #' ends at x=200 and '335' starts at x=195.
    lines = [line("Invoice #", 108, 299, 200, 320), line("335", 195, 300, 250, 322),
             line("DATED: 22/07/2026", 826, 301, 1008, 327)]
    fields = extraction.extract_fields(lines)
    assert fields["invoice_number"] == "335"
    assert fields["invoice_date"] == "2026-07-22"


def test_our_own_tax_numbers_are_not_the_suppliers(monkeypatch):
    # The buyer (our company) is printed on the bill too; its NTN / STRN must not land in the Supplier fields.
    monkeypatch.setattr(extraction.config, "BUYER_TAX_NUMBERS", ["7654321", "1999999999999"])
    lines = [
        line("NTN:7654321 |STRN:1999999999999", 100, 100, 500, 130),       # buyer, written first
        line("N.T.N. 2541416-0", 100, 200, 400, 230),                      # supplier
        line("SALES TAX REG. NO. 02-04-5605-004-46", 100, 300, 600, 330),
        line("STN L9-99-9999-999-99", 100, 400, 500, 430),                  # buyer, OCR read 1 as L
    ]
    fields = extraction.extract_fields(lines)
    assert fields["supplier_ntn"] == "2541416-0"
    assert fields["supplier_strn"] == "02-04-5605-004-46"


def test_more_labels():
    lines = [
        line("Inv No. 3321", 100, 100, 300, 130),
        line("FBR INV NO: F891578DID67RFK816974", 100, 200, 600, 230),
        line("P/O:", 100, 300, 160, 330), line("219975 DC-1678", 200, 300, 400, 330),
        line("Total (Excl.GST):", 100, 400, 300, 430), line("116,483.60", 500, 400, 650, 430),
        line("Total GST:", 100, 500, 300, 530), line("20,967.05", 500, 500, 650, 530),
        line("Total Inc. Tax:", 100, 600, 300, 630), line("137,450.65", 500, 600, 650, 630),
        line("FIFTY-THREE THOUSAND ONE HUNDRED ONLY", 100, 700, 700, 730),
    ]
    fields = extraction.extract_fields(lines)
    assert fields["invoice_number"] == "3321"
    assert fields["fbr_invoice_number"] == "F891578DID67RFK816974"
    assert fields["po_number"] == "219975"
    assert fields["subtotal"] == "116483.60"
    assert fields["tax"] == "20967.05"
    assert fields["total_due"] == "137450.65"
    assert fields["amount_in_words"] == "FIFTY-THREE THOUSAND ONE HUNDRED ONLY"


def test_a_rate_is_not_an_amount():
    lines = [line("Sales Tax :", 100, 100, 250, 130), line("18 %", 400, 100, 450, 130),
             line("100% COTTON", 100, 200, 300, 230)]
    fields = extraction.extract_fields(lines)
    assert fields["tax"] is None
    assert fields["sales_tax_rate"] == "18"


def test_supplier_name_from_its_label():
    lines = [line("Orignal", 100, 50, 300, 80),
             line("Supplier's Name Chand Electrical Corporation", 100, 100, 600, 130),
             line("Buyer's Name", 100, 150, 300, 180)]
    assert extraction.extract_fields(lines)["vendor_name"] == "Chand Electrical Corporation"


def test_supplier_details_block():
    lines = [
        line("SALES TAX INVOICE", 400, 50, 600, 80),
        line("Date: 06-07-2026", 600, 100, 750, 130),
        line("Supplier's Details", 100, 200, 260, 230),
        line("Customer's Details", 600, 200, 760, 230),
        line("Nime: AREEZ TEXTILE (PRIVATE) LIMITED", 100, 260, 450, 290),
        line("Name: EXAMPLE BUYER MILLS LTD", 600, 260, 900, 290),
        line("Acdress: D-123/B, SITE, Karachi", 100, 300, 450, 330),
        line("Address: 307, Cotton Exchange Building", 600, 300, 950, 330),
    ]
    fields = extraction.extract_fields(lines)
    assert fields["vendor_name"] == "AREEZ TEXTILE (PRIVATE) LIMITED"
    assert fields["supplier_address"] == "D-123/B, SITE, Karachi"


def test_thousands_dots_read_by_ocr():
    assert extraction.normalize_amount("369.201.35") == "369201.35"     # OCR read the commas as dots
    assert extraction.normalize_amount("12.50") == "12.50"
    assert extraction.normalize_amount("31,200.005,616.00") == "616.00"  # two numbers run together: unchanged


def test_label_at_the_end_of_a_line():
    lines = [line("149-Cotton Exchange Building Karachi Invoice #", 100, 100, 600, 130),
             line("3162-23", 650, 100, 750, 130)]
    assert extraction.extract_fields(lines)["invoice_number"] == "3162-23"


def test_amount_next_to_a_lone_amount_word():
    lines = [line("QTY", 300, 100, 340, 120), line("AMOUNT", 500, 100, 580, 120),
             line("25", 300, 140, 330, 160), line("67250", 500, 140, 580, 160),
             line("AMOUNT", 400, 300, 480, 320), line("131500", 500, 300, 580, 320),
             line("TOTAL AMOUNT", 350, 360, 480, 380), line("155170", 500, 360, 580, 380)]
    fields = extraction.extract_fields(lines)
    assert fields["subtotal"] == "131500"
    assert fields["total_due"] == "155170"


def test_supplier_name_and_address_heading_misread_by_ocr():
    lines = [
        line("SUPPUER'S NAME & ADDRESS", 600, 100, 800, 120),
        line("Hi Q Suppliers", 630, 125, 720, 140, score=0.8),
        line("13A Block H Alfallah Park Multan", 630, 142, 820, 158),
        line("BUYER'S NAME & ADDRESS", 100, 200, 300, 220),
        line("Example Buyer Mills Limited", 100, 225, 300, 240),
    ]
    fields = extraction.extract_fields(lines)
    assert fields["vendor_name"] == "Hi Q Suppliers"
    assert fields["supplier_address"] == "13A Block H Alfallah Park Multan"


def test_table_header_and_total_misread_by_ocr():
    for quantity in ["Ouantity", "Qsantity", "Q.antity", "Q. antity", "Cu antity"]:
        lines = [
            line(quantity, 100, 100, 160, 120), line("Description", 200, 100, 300, 120), line("Value", 500, 100, 560, 120),
            line("4", 650, 104, 660, 116),                                   # a stray number in the header row
            line("10", 110, 140, 130, 160), line("Printed Label", 200, 140, 320, 160), line("1000.00", 500, 140, 580, 160),
            line("Totai", 100, 180, 150, 200), line("1000.00", 500, 180, 580, 200),
        ]
        items = extraction.extract_line_items(lines)
        assert len(items) == 1, quantity
        assert items[0]["quantity"] == "10" and items[0]["amount"] == "1000.00"
        assert extraction.extract_fields(lines)["subtotal"] == "1000.00"
    assert not extraction.looks_like("metal", "total")                     # a short word may differ by 1 letter only
