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
    ]
    fields = extraction.extract_fields(lines)
    assert fields["invoice_number"] == "3321"
    assert fields["fbr_invoice_number"] == "F891578DID67RFK816974"
    assert fields["po_number"] == "219975"
    assert fields["subtotal"] == "116483.60"
    assert fields["tax"] == "20967.05"
    assert fields["total_due"] == "137450.65"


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


def test_amount_label_misread_by_ocr():
    lines = [line("Tetal Value Eacl: PICR 12,788.00", 500, 400, 590, 410),
             line("ST Amounn PKR 2,301.84", 520, 415, 590, 425),
             line("Grand Total: PKR 15,089.84", 490, 440, 590, 450)]
    fields = extraction.extract_fields(lines)
    assert fields["subtotal"] == "12788.00"
    assert fields["tax"] == "2301.84"
    assert extraction.text_after_misread_label("Sales Tax Reg No 12", "sales tax @") is None   # only plain-word labels


def bill_with_one_item(ocr_tax):
    """A bill whose table header OCR could not read; the summary tax was misread as ocr_tax."""
    return [
        line("Self Adhesive Sticker", 54, 282, 115, 295), line("Label", 54, 294, 72, 301),
        line("HS Code: 411.4300", 53, 301, 101, 311), line("Qty: 5.000", 223, 288, 246, 295),
        line("12,144,800", 338, 288, 365, 298), line("14,329.920", 557, 293, 589, 303),
        line("TOTAL", 310, 340, 336, 353), line("12.144.00", 344, 340, 380, 350),
        line("2.185.92", 477, 344, 509, 354), line("14,329.920", 553, 345, 593, 355),
        line("ST Amount: PKR " + ocr_tax, 514, 422, 580, 433),
        line("Grand Total: PKR 14,329.92", 484, 446, 586, 456),
    ]


def test_total_row_that_adds_up_wins_over_a_misread_amount():
    fields = extraction.extract_fields(bill_with_one_item("3,485.93"))
    assert (fields["subtotal"], fields["tax"], fields["total_due"]) == ("12144.00", "2185.92", "14329.92")


def test_swapped_subtotal_and_tax_are_fixed_by_the_total_row():
    lines = [line("Value Excl. Tax", 100, 100, 200, 120), line("8100", 400, 100, 450, 120),
             line("Sales Tax Amount", 100, 130, 200, 150), line("45000.00", 400, 130, 450, 150),
             line("Total=", 100, 300, 140, 320), line("45000", 300, 300, 350, 320), line("8100", 400, 300, 450, 320),
             line("53100", 500, 300, 550, 320)]
    fields = extraction.extract_fields(lines)
    assert (fields["subtotal"], fields["tax"]) == ("45000.00", "8100.00")


def test_one_item_from_the_total_row_when_the_header_is_unreadable():
    items = extraction.extract_line_items(bill_with_one_item("2,185.92"))
    assert items == [{"description": "Self Adhesive Sticker Label", "hs_code": "", "uom": "", "quantity": "5.000",
                      "rate": "", "amount": "12144.00", "tax_rate": "18", "sales_tax": "2185.92",
                      "amount_incl_tax": "14329.92"}]


def test_supplier_particulars_block_with_separate_name_label():
    lines = [line("SELLER'S PARTICULARS", 128, 149, 301, 165), line("BUYER'S PARTICULARS", 659, 145, 793, 158),
             line("HAFIZ MUHAMMAD SALEEM CORPORATION", 126, 162, 312, 178), line("Name:", 82, 168, 112, 179),
             line("Address: P-35-A, PALM VILLAS, FAISALABAD.", 81, 177, 276, 194)]
    fields = extraction.extract_fields(lines)
    assert fields["vendor_name"] == "HAFIZ MUHAMMAD SALEEM CORPORATION"
    assert fields["supplier_address"] == "P-35-A, PALM VILLAS, FAISALABAD."


def test_zero_rated_bill_keeps_its_amounts():
    fields = {"subtotal": "10000.00", "tax": "0.00", "further_tax": None, "discount": None, "total_due": "10000.00"}
    assert extraction.amounts_add_up(fields)


def test_total_row_is_not_used_when_further_tax_does_not_fit():
    lines = [line("Value Excl. Tax", 100, 100, 200, 120), line("10000", 400, 100, 450, 120),
             line("Further Tax", 100, 130, 200, 150), line("400", 400, 130, 450, 150),
             line("Grand Total", 100, 160, 200, 180), line("12280", 400, 160, 450, 180),
             line("TOTAL", 100, 300, 140, 320), line("10000", 300, 300, 350, 320), line("1800", 400, 300, 450, 320),
             line("11800", 500, 300, 550, 320)]
    fields = extraction.extract_fields(lines)
    assert fields["total_due"] == "12280"                    # not replaced by 11800 (that would not add up either)


def test_misread_subtotal_label_is_not_the_total_due():
    lines = [line("Totai Amount Excl. Tax 12,144.00", 100, 100, 400, 120)]
    assert extraction.find_amount(lines, extraction.TOTAL_DUE_LABELS) is None


def test_hs_code_line_but_not_item_names_starting_with_hs():
    assert extraction.is_hs_code_line("HS Code: 4819.1000")
    assert extraction.is_hs_code_line("HS: 4819")
    assert not extraction.is_hs_code_line("HSD Diesel")
    assert not extraction.is_hs_code_line("HSS Drill Bit 10mm")


def test_header_value_with_words_is_not_a_single_item():
    lines = [line("Invoice Value: 14,329.92", 400, 50, 590, 60),
             line("TOTAL", 310, 340, 336, 353), line("12.144.00", 344, 340, 380, 350),
             line("2.185.92", 477, 344, 509, 354), line("14,329.920", 553, 345, 593, 355)]
    assert extraction.extract_line_items(lines) == []


def grandsons_bill():
    """A bill whose numbers sit at the top of the cell and the description under them; no tax columns."""
    return [
        line("Value Excluding", 516, 270, 601, 289), line("Rate", 470, 279, 500, 298),
        line("Sales Tax", 532, 284, 587, 301), line("Quantity", 386, 286, 431, 300),
        line("Description Of Goods", 162, 291, 273, 312), line("S.", 62, 298, 76, 311),
        line("33,795.00", 552, 302, 604, 321), line("2.5000", 478, 306, 516, 324), line("No.", 59, 309, 81, 325),
        line("13,518.00 Mtr", 378, 311, 445, 328), line("(HSC # 5808.1000)", 263, 315, 355, 334),
        line("606-Cor00184-01,Packaging Cord", 83, 322, 244, 342), line("1", 61, 327, 79, 345),
        line("Local", 85, 342, 113, 355),
        line("33,795.00", 566, 608, 617, 624), line("Total Value Rs.", 378, 616, 456, 633),
        line("6,083.10", 572, 625, 618, 643), line("18 %", 484, 633, 517, 648), line("Sales Tax @", 378, 635, 445, 652),
        line("39,878.10", 570, 700, 621, 718), line("Total Amount Rs.", 381, 710, 471, 726),
    ]


def test_item_split_over_two_rows_is_one_item_with_hs_code_and_unit():
    items = extraction.extract_line_items(grandsons_bill())
    assert len(items) == 1
    item = items[0]
    assert item["description"] == "606-Cor00184-01,Packaging Cord Local"   # no 'S.', 'No.', '1' or HS code in it
    assert (item["hs_code"], item["uom"], item["quantity"]) == ("5808.1000", "Mtr", "13518.00")
    assert (item["rate"], item["amount"]) == ("2.5000", "33795.00")


def test_tax_columns_filled_from_the_bill_when_they_add_up():
    lines = grandsons_bill()
    fields = extraction.extract_fields(lines)
    items = extraction.extract_line_items(lines)
    extraction.fill_tax_from_header(items, fields)
    assert (items[0]["tax_rate"], items[0]["sales_tax"], items[0]["amount_incl_tax"]) == ("18", "6083.10", "39878.10")


def test_tax_columns_not_filled_when_they_do_not_add_up():
    items = [{"amount": "1000.00", "sales_tax": "", "amount_incl_tax": "", "tax_rate": ""}]
    extraction.fill_tax_from_header(items, {"sales_tax_rate": "18", "tax": "500.00"})
    assert items[0]["sales_tax"] == ""


def test_total_row_without_the_word_total_is_not_an_item():
    lines = [line("DESCRIPTION", 204, 290, 277, 303), line("UNIT", 361, 290, 392, 303),
             line("QTY", 409, 289, 436, 303), line("RATE", 452, 290, 484, 303), line("AMOUNT", 499, 287, 551, 304),
             line("VAILS HIGH RANGE", 131, 302, 228, 315), line("EA", 368, 303, 386, 316), line("25", 414, 302, 430, 316),
             line("2690", 453, 300, 481, 317), line("67250", 507, 301, 540, 315),
             line("VAILS LOW RANGE", 130, 318, 225, 331), line("EA", 368, 318, 386, 331), line("25", 415, 318, 431, 331),
             line("2570", 455, 318, 481, 331), line("64250", 509, 318, 541, 331),
             line("131500", 508, 352, 542, 366), line("AMOUNT", 432, 353, 480, 364)]
    items = extraction.extract_line_items(lines)
    assert [item["amount"] for item in items] == ["67250", "64250"]


def test_total_row_with_total_quantity_is_not_an_item():
    # 13 + 92 = 105 and 728 + 5152 = 5880: the row under the items is their total, printed without "Total".
    lines = [line("QTY", 867, 599, 898, 619), line("Rate", 925, 599, 961, 618), line("AMOUNT EXTAX", 979, 590, 1041, 625),
             line("ITEM DESCRIPTION", 598, 601, 718, 617),
             line("Inlay card", 471, 648, 544, 662), line("13", 873, 645, 892, 663), line("56", 933, 644, 954, 663),
             line("728", 995, 643, 1026, 662),
             line("Cotton Kids", 471, 692, 543, 706), line("92", 873, 688, 892, 706), line("56", 933, 688, 954, 706),
             line("5152", 993, 687, 1029, 706),
             line("105", 870, 721, 897, 739), line("5,880.00", 982, 719, 1040, 736)]
    items = extraction.extract_line_items(lines)
    assert [item["amount"] for item in items] == ["728", "5152"]


def test_total_word_printed_under_its_numbers():
    # "Total" sits a little lower than its numbers, so OCR puts it on a row of its own.
    lines = [line("Qty", 730, 901, 769, 929), line("Rate", 811, 902, 858, 925), line("Excl Val", 898, 901, 976, 924),
             line("Tax Val.", 1085, 896, 1165, 920), line("Incl Val.", 1406, 892, 1485, 915),
             line("Description", 342, 908, 452, 932),
             line("Corrugated Carton", 298, 955, 487, 977), line("184.00", 719, 951, 777, 971),
             line("70.60", 802, 949, 850, 970), line("12,990.40", 889, 945, 969, 970),
             line("2,338.27", 1079, 945, 1152, 966), line("15,328.67", 1408, 940, 1489, 961),
             line("12,990.40", 890, 1007, 972, 1031), line("2,338.27", 1078, 1003, 1153, 1031),
             line("15,328.67", 1407, 998, 1490, 1022), line("184", 720, 1012, 754, 1032),
             line("Total", 248, 1018, 295, 1040)]
    fields = extraction.extract_fields(lines)
    assert (fields["subtotal"], fields["tax"], fields["total_due"]) == ("12990.40", "2338.27", "15328.67")


def test_sales_tax_at_without_a_space():
    lines = [line("Total Value Rs.", 992, 1657, 1194, 1692), line("91,800.00", 1494, 1641, 1627, 1679),
             line("Sales Tax@", 992, 1707, 1163, 1743), line("18%", 1275, 1697, 1359, 1739),
             line("16,524.00", 1496, 1691, 1627, 1729),
             line("Total Including Sales Tax", 996, 1801, 1338, 1844), line("108,324.00", 1486, 1790, 1630, 1830)]
    assert extraction.extract_fields(lines)["tax"] == "16524.00"


def test_supplier_address_next_to_address_label_on_the_supplier_side():
    # Seller and buyer blocks side by side, both with "Address:". The supplier's is on the left.
    lines = [line("Seller Information", 281, 482, 484, 506), line("Buyer Information", 1089, 475, 1298, 505),
             line("Bussiness Name:", 89, 563, 245, 583), line("HAFIZ TRADERS & PACKAGES", 293, 561, 556, 583),
             line("Bussiness Name:", 872, 560, 1026, 580), line("SAPPHIRE TEXTILE MILLS LIMITED", 1078, 556, 1383, 579),
             line("CNIC/NTN:", 90, 605, 192, 629), line("4990676", 297, 606, 380, 627),
             line("Address:", 873, 683, 956, 707), line("307, COTTON EXCHANGE BUILDING,I.I", 1096, 682, 1440, 703),
             line("Address:", 87, 690, 172, 714), line("P-70, Danyal Garden, Pull Abdullah,", 302, 689, 624, 713),
             line("Sammundri Road, Faisalabad", 301, 721, 566, 746)]
    fields = extraction.extract_fields(lines)
    assert fields["vendor_name"] == "HAFIZ TRADERS & PACKAGES"
    assert fields["supplier_address"] == "P-70, Danyal Garden, Pull Abdullah, Sammundri Road, Faisalabad"


def test_supplier_name_is_the_top_line_even_when_ocr_lists_it_later():
    lines = [line("SALE TAX INVOICE", 624, 177, 1089, 231), line("PACKAGES", 302, 286, 418, 321),
             line("HA PACKAGES", 725, 273, 990, 311),
             line("Rana Street Sumble Chowk Sant Singh Road Faisalabad", 564, 318, 1152, 352)]
    fields = extraction.extract_fields(lines)
    assert fields["vendor_name"] == "HA PACKAGES"
    assert fields["supplier_address"] == "Rana Street Sumble Chowk Sant Singh Road Faisalabad"


def test_supplier_tax_numbers_in_other_shapes():
    lines = [line("SalesTax Reg. No: 32-77-8763-635-07,NTN: E575594", 181, 273, 680, 296)]
    fields = extraction.extract_fields(lines)
    assert (fields["supplier_strn"], fields["supplier_ntn"]) == ("32-77-8763-635-07", "E575594")

    lines = [line("SALESTAXREG. NO. 02-04-5605-004-46", 434, 300, 1027, 365)]
    assert extraction.extract_fields(lines)["supplier_strn"] == "02-04-5605-004-46"
    lines = [line("SALES TAX REG. NO.02-04-5605-004-46", 434, 300, 1027, 365)]
    assert extraction.extract_fields(lines)["supplier_strn"] == "02-04-5605-004-46"

    lines = [line("S.T. Reg. No. 3277876133358, N.T.N 7299363-3", 100, 100, 600, 130)]
    assert extraction.extract_fields(lines)["supplier_ntn"] == "7299363-3"

    lines = [line("NTN Number: 6832197", 100, 100, 400, 130)]
    assert extraction.extract_fields(lines)["supplier_ntn"] == "6832197"


def test_fbr_number_is_never_the_invoice_number():
    # HI Q Suppliers: "Ref No" is their invoice number, "InvNo" is FBR's digital invoice number.
    lines = [line("Ref No: SAPP-03-462", 882, 424, 1117, 452),
             line("InvNo:3530193690749DI9AUK79022454", 885, 530, 1326, 559)]
    fields = extraction.extract_fields(lines)
    assert fields["invoice_number"] == "SAPP-03-462"
    assert fields["fbr_invoice_number"] == "3530193690749DI9AUK79022454"


def test_invoice_number_written_inside_another_line():
    lines = [line("Invoice #", 1054, 313, 1154, 338), line("3310066900937DI3ERBBO319271", 1170, 313, 1500, 338),
             line("Date 08/07/2026", 1103, 373, 1310, 400), line("Ref DC#7226 INV#733", 1345, 373, 1602, 400)]
    fields = extraction.extract_fields(lines)
    assert fields["invoice_number"] == "733"
    assert fields["fbr_invoice_number"] == "3310066900937DI3ERBBO319271"


def test_more_labels_seen_on_the_uploaded_bills():
    lines = [line("Invoice No", 1140, 428, 1260, 452), line(":", 1300, 428, 1310, 452),
             line("2026071215", 1353, 427, 1500, 452),
             line("Dated", 1136, 468, 1209, 499), line(": 17-Jul-2026", 1320, 472, 1480, 499),
             line("Contract # :", 100, 600, 220, 625), line("221500", 300, 600, 380, 625),
             line("PRALInvoice Number:4220138450033DIC017XM615564", 100, 700, 700, 725),
             line("G.Total :", 1010, 1687, 1154, 1719), line("Rs. 499,140.24", 1300, 1687, 1500, 1719)]
    fields = extraction.extract_fields(lines)
    assert fields["invoice_number"] == "2026071215"
    assert fields["invoice_date"] == "2026-07-17"
    assert fields["po_number"] == "221500"
    assert fields["fbr_invoice_number"] == "4220138450033DIC017XM615564"
    assert fields["total_due"] == "499140.24"


def test_global_industrial_bill():
    # Name in a logo on two lines, STRN as "Registration No", tax as '18% GST', totals 'TOTAL:' + 'G.Total'.
    lines = [line("GLOBAL INDUSTRIAL", 533, 323, 1131, 384), line("BUSINESS CORPORATION", 649, 386, 1020, 418),
             line("Global Industrial Business", 160, 546, 614, 582), line("Corporation", 160, 587, 370, 622),
             line("Din Cottage 1st Floor 4-Egerton Rd Behind National", 158, 618, 758, 656),
             line("Tower Lhr", 160, 656, 280, 681), line("email : global.ibcorp@gmail.com", 159, 680, 553, 716),
             line("Registration No:3230148592880", 161, 711, 576, 746), line("NTN:E672205-4", 161, 746, 368, 774),
             line("TOTAL:", 1055, 1606, 1154, 1634), line("423,000.20", 1359, 1599, 1495, 1629),
             line("18% GST", 1042, 1641, 1155, 1669), line("76,140.04", 1374, 1635, 1495, 1665),
             line("G.Total :", 1010, 1687, 1154, 1719), line("Rs. 499,140.24", 1250, 1682, 1495, 1716)]
    fields = extraction.extract_fields(lines)
    assert fields["vendor_name"] == "GLOBAL INDUSTRIAL BUSINESS CORPORATION"
    assert fields["supplier_address"] == "Din Cottage 1st Floor 4-Egerton Rd Behind National Tower Lhr"
    assert (fields["supplier_ntn"], fields["supplier_strn"]) == ("E672205-4", "3230148592880")
    assert (fields["subtotal"], fields["tax"], fields["total_due"]) == ("423000.20", "76140.04", "499140.24")
    assert fields["sales_tax_rate"] == "18"


def test_more_date_shapes():
    assert extraction.normalize_date("27-07-26") == "2026-07-27"
    assert extraction.normalize_date("19/Jun/2026") == "2026-06-19"


def test_total_quantity_added_up_from_the_items():
    fields = {"total_quantity": None}
    extraction.fill_total_quantity_from_items(fields, [{"quantity": "63.00"}, {"quantity": "21.00"}, {"quantity": "648"}])
    assert fields["total_quantity"] == "732"
    fields = {"total_quantity": None}
    extraction.fill_total_quantity_from_items(fields, [{"quantity": "63.00"}, {"quantity": ""}])
    assert fields["total_quantity"] is None                 # one item without a quantity: leave it empty


def test_supplier_name_and_address_heading():
    lines = [line("SUPPLIER'S NAME & ADDRESS", 928, 240, 1118, 258), line("HI Q Suppliers", 965, 258, 1052, 272),
             line("13A Block H Alfallah Park Multan Road, , Lahore", 964, 275, 1255, 294)]
    assert extraction.extract_fields(lines)["vendor_name"] == "HI Q Suppliers"


def test_heading_words_written_under_each_other_make_one_column():
    lines = [line("G.S.T.", 486, 221, 519, 235), line("Value", 434, 222, 464, 236), line("Qty", 323, 232, 344, 248),
             line("Rate", 376, 232, 402, 247), line("Payable", 485, 232, 526, 246), line("Exclusive", 415, 233, 464, 247),
             line("Taxes", 435, 245, 467, 259), line("Amount", 503, 245, 544, 259),
             line("2.00", 320, 262, 345, 277), line("22,500.00", 355, 262, 401, 276),
             line("45,000.00", 420, 261, 466, 275), line("8,100.00", 503, 260, 544, 274)]
    item = extraction.extract_line_items(lines)[0]
    assert (item["amount"], item["sales_tax"]) == ("45000.00", "8100.00")     # 'G.S.T. Payable Amount' is the tax


def test_total_exlc_heading_is_value_excl_tax():
    # Some bills print "Total Exlc." (sic) next to "Total Incl. GST".
    assert extraction.column_name("Total Exlc.") == "amount"
    assert extraction.column_name("Total Incl. GST") == "amount_incl_tax"


def test_words_in_the_hs_code_column_are_the_description():
    # The bill's description was read into the HS code column; the description column stayed empty.
    item = {"hs_code": "MACHINE CIL (WHITE OIL)", "description": ""}
    extraction.fix_item(item)
    assert item["hs_code"] == ""
    assert item["description"] == "MACHINE CIL (WHITE OIL)"
    # A real HS code stays where it is.
    item = {"hs_code": "9606.1000", "description": "ZIP HIDDEN WHITE 19"}
    extraction.fix_item(item)
    assert item["hs_code"] == "9606.1000"
    assert item["description"] == "ZIP HIDDEN WHITE 19"
    # The code with the description after it is still split as before.
    item = {"hs_code": "4819.1000MATT LAMINATE", "description": ""}
    extraction.fix_item(item)
    assert item["hs_code"] == "4819.1000"
    assert item["description"] == "MATT LAMINATE"


def test_hs_code_taken_out_of_a_description():
    assert extraction.take_hs_code_out("Label No:025 A (HSC # 5807.9000)") == ("5807.9000", "Label No:025 A")
    assert extraction.take_hs_code_out("HSD Diesel 1234.5678") == ("", "HSD Diesel 1234.5678")
    assert extraction.take_hs_code_out("Brushes") == ("", "Brushes")


def test_total_heading_printed_lower_with_rates_under_it_is_not_the_total_row():
    lines = [line("SALESTAX", 813, 473, 911, 492), line("Sr.#", 83, 475, 125, 498), line("DESCRIPTION", 216, 475, 339, 498),
             line("FUR. TAX", 926, 475, 1011, 493), line("QNTY", 457, 479, 511, 501), line("UNT", 532, 480, 576, 502),
             line("RATE", 608, 481, 661, 503), line("AMOUNT", 712, 483, 792, 504), line("TOTAL", 1040, 487, 1101, 509),
             line("@18%", 837, 497, 892, 519), line("@0.00%", 931, 498, 1000, 520),
             line("1VGA CABLE", 110, 514, 218, 538), line("10.00NOS", 490, 523, 568, 540), line("435.00", 639, 525, 690, 542),
             line("4,350.00", 744, 525, 810, 545), line("783.00", 866, 528, 917, 545), line("0.00", 975, 529, 1011, 547),
             line("5,133.00", 1063, 530, 1126, 548)]
    item = extraction.extract_line_items(lines)[0]
    assert (item["quantity"], item["uom"], item["rate"], item["amount"]) == ("10.00", "NOS", "435.00", "4350.00")
    assert (item["sales_tax"], item["amount_incl_tax"]) == ("783.00", "5133.00")      # 'FUR. TAX' is not the sales tax
