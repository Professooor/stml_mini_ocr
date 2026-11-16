"""Read an invoice page from its OCR text, with simple rules.

How to read this file (top to bottom):
    1. The fields of the form          what we want to fill in
    2. The labels                      the words printed before each value ("Invoice No", "NTN" ...)
    3. extract_fields()                the header fields of one page, one line per field
    4. Find a value by its label       look for the label, then take the value next to it
    5. Where is the value?             on the label's line, to its right, or below it
    6. Clean a value                   keep '0545475-1', drop 'DATED: 22/07/2026' ...
    7. Line items                      the rows of the items table
    8. Small text helpers              has_digit(), find_numbers() ...

Every OCR line looks like {"text": "Invoice #: 261", "score": 0.98, "box": [x1, y1, x2, y2]}
(box = left, top, right, bottom of the text on the page image).
"""
from datetime import datetime

from app import config


# =====================================================================================
# 1. The fields of the form, in the form's order
#    HEADER_FIELDS -> one row in XXDA_INVOICE_HEADERS, LINE_FIELDS -> one row per line in XXDA_INVOICE_LINES
# =====================================================================================

HEADER_FIELDS = (
    # Supplier
    "vendor_name",            # Supplier Name *
    "supplier_ntn",           # Supplier NTN
    "supplier_strn",          # Supplier STRN / GST No.
    "supplier_address",       # Supplier Address
    # Invoice
    "invoice_number",         # Invoice Number *
    "invoice_date",           # Invoice Date *
    "fbr_invoice_number",     # FBR Invoice Number
    "po_number",              # PO Number
    "gate_pass_number",       # Gate Pass Number
    "currency",               # Currency
    # Amounts
    "subtotal",               # Value excl. Tax
    "discount",               # Discount
    "sales_tax_rate",         # Sales Tax %
    "tax",                    # Sales Tax
    "further_tax",            # Further Tax
    "total_due",              # Total incl. Tax *
    "total_quantity",         # Total Quantity
    "amount_in_words",        # Amount in Words
)

LINE_FIELDS = (
    "description",            # Description
    "hs_code",                # HS Code
    "uom",                    # UOM
    "quantity",               # Quantity
    "rate",                   # Rate
    "amount",                 # Value excl. Tax
    "tax_rate",               # Tax %
    "sales_tax",              # Sales Tax
    "amount_incl_tax",        # Value incl. Tax
)


# =====================================================================================
# 2. The labels printed before each value, in the form's order (small letters).
#    A longer label comes before a shorter one that starts the same way ("dated" before "date").
# =====================================================================================

# Supplier. Most bills print the name without a label: then find_vendor_line() takes the first clear line.
VENDOR_NAME_LABELS = ["supplier's name", "supplier name", "suppliers name", "seller's name", "seller name",
                      "vendor name"]
# Some bills print a "Supplier's Details" block (next to "Customer's Details"):
# its 1st line is "Name: ...", its 2nd line "Address: ..." (OCR often misreads those two words).
SUPPLIER_BLOCK_LABELS = ["supplier's details", "supplier details", "supplier info", "seller's details",
                         "seller details", "seller info"]
# Our own NTN / STRN (BUYER_TAX_NUMBERS in .env) is skipped, so the buyer's numbers never land here.
SUPPLIER_NTN_LABELS = ["ntn", "n.t.n", "cnic/ntn", "strn: ntn", "strn:ntn", "national tax no"]
SUPPLIER_STRN_LABELS = ["sales tax registration", "sales tax reg", "sales taxreg", "sale: tax reg", "sales tax no",
                        "sales tax #", "st registration", "st reg", "s/t reg", "s.t.r.n", "strn", "stn", "gst",
                        "cst:"]                                          # OCR of "GST:"

# Invoice
INVOICE_NUMBER_LABELS = ["invoice number", "invoice no", "invoice #", "invoice#", "invoice:", "inv no", "inv. no", "inv.#",
                         "inv #", "inv#", "st inv no", "gst inv", "c inv", "bill no", "bill #",
                         "involce no", "invaice no", "invaice #", "imvoice #"]        # OCR misreads at low DPI
INVOICE_DATE_LABELS = ["invoice date", "involce date", "inveice date", "invaice date", "dated", "date"]
FBR_INVOICE_NUMBER_LABELS = ["fbr invoice #", "fbr invoice no", "fbr invoice", "fbrinvoice", "fbr lnvoice", "fbr inv",
                             "fbr #", "fbr no", "fer inv", "feir inv", "ferinv", "pral invoice #", "irn",
                             "digital invoice", "digita! invoice"]
PO_NUMBER_LABELS = ["purchase order", "po number", "p.o. no", "p.o no", "po. no", "po no", "p o no", "p.o. #",
                    "p.o #", "p.o.#", "po #", "po#", "po.#", "po ref", "p/o", "party po", "customer po", "po-"]
GATE_PASS_NUMBER_LABELS = ["gate pass", "gatepass"]

# Amounts (totals sit at the bottom of the page, in the rightmost column).
# A value with a % sign is a rate, never an amount.
SUBTOTAL_LABELS = ["total value excl", "total (excl", "total excl", "value excluding", "value excl", "amount excl",
                   "amount exclusive", "value before tax", "goods value", "sub total", "subtotal", "gross sale",
                   "gross total"]
DISCOUNT_LABELS = ["discount", "total discount", "invoice discount"]
SALES_TAX_RATE_LABELS = ["sales tax @", "add s. tax", "gst @", "gst (", "sales tax (", "s.tax @", "sales tax rate",
                         "st rate", "sales tax :", "sales tax:", "sale tax", "@"]
TAX_LABELS = ["st amount", "sales tax amount", "total sales tax", "total gst", "value of sales tax", "add s. tax",
              "sales tax @", "sales tax :", "sales tax:", "sales tax (", "gst (", "s.tax @",
              "gst:", "gst :"]           # "GST: 17,712.00" (a registration no. "GST: 03-00-4151-741-19" is skipped)
FURTHER_TAX_LABELS = ["further tax", "futher tax", "further s.tax", "fur.tax", "fur. tax", "extra tax",
                      "additional tax"]
TOTAL_DUE_LABELS = ["grand total", "amount due", "net tax inclusive value", "net invoice value", "invoice total",
                    "invocie total", "total inc. tax", "total inc.tax", "total (incl", "value tax inclusive",
                    "value including", "total amount", "amount payable", "net payable", "** total", "total:", "total"]
TOTAL_QUANTITY_LABELS = ["total sold quantity", "total quantity", "total qty"]
AMOUNT_IN_WORDS_LABELS = ["amount in words", "amo unt in words", "total in words", "tctal in words", "in words",
                          "rupees"]

# A line that starts with one of these labels is a label line ('Date: 06-07-2026'), not the supplier's name.
ALL_LABELS = [SUPPLIER_NTN_LABELS, SUPPLIER_STRN_LABELS, INVOICE_NUMBER_LABELS, INVOICE_DATE_LABELS,
              FBR_INVOICE_NUMBER_LABELS, PO_NUMBER_LABELS, GATE_PASS_NUMBER_LABELS]

# Words printed in big letters at the top of a bill that are not the supplier's name.
NOT_A_NAME = ("invoice", "tax", "sales", "digital", "copy", "challan", "duplicate", "original", "system", "customer")
# A "name" that starts like this is really the next label.
NEXT_LABEL_WORDS = ["buyer", "buver", "customer", "address", "ntn", "strn"]

# Date shapes seen on real invoices. Day comes before month (Pakistan style).
# The month-first American shape is last, so it is used only when nothing else fits.
DATE_FORMATS = [
    "%d/%m/%Y",               # 13/07/2026
    "%d-%m-%Y",               # 10-07-2026
    "%d-%b-%y",               # 31-Jul-26
    "%d-%b-%Y",               # 24-Jun-2026
    "%d-%B-%Y",               # 29-July-2026
    "%B %d, %Y",              # July 08, 2026
    "%B %d. %Y",              # July 25. 2026 (OCR read the comma as a dot)
    "%m/%d/%Y %I:%M:%S %p",   # 6/20/2026 12:00:00 AM
]


# =====================================================================================
# 3. The header fields of one page, in the form's order
# =====================================================================================

def extract_fields(lines):
    """Return every field of the form; a field that was not found is None."""
    fields = {}

    # ---------- Supplier ----------
    fields["vendor_name"] = find_supplier_name(lines)
    fields["supplier_ntn"] = find_checked(lines, SUPPLIER_NTN_LABELS, normalize_ntn)
    fields["supplier_strn"] = find_checked(lines, SUPPLIER_STRN_LABELS, normalize_strn)
    fields["supplier_address"] = find_supplier_address(lines)

    # ---------- Invoice ----------
    fields["invoice_number"] = find_checked(lines, INVOICE_NUMBER_LABELS, normalize_code)
    fields["invoice_date"] = find_checked(lines, INVOICE_DATE_LABELS, normalize_date)
    fields["fbr_invoice_number"] = find_checked(lines, FBR_INVOICE_NUMBER_LABELS, normalize_code)
    fields["po_number"] = find_checked(lines, PO_NUMBER_LABELS, normalize_po)
    fields["gate_pass_number"] = find_checked(lines, GATE_PASS_NUMBER_LABELS, normalize_code)
    fields["currency"] = find_currency(lines)

    # ---------- Amounts ----------
    fields["subtotal"] = find_amount(lines, SUBTOTAL_LABELS)
    fields["discount"] = find_amount(lines, DISCOUNT_LABELS)
    fields["sales_tax_rate"] = find_checked(lines, SALES_TAX_RATE_LABELS, normalize_rate)
    fields["tax"] = find_amount(lines, TAX_LABELS)
    fields["further_tax"] = find_amount(lines, FURTHER_TAX_LABELS)
    fields["total_due"] = find_amount(lines, TOTAL_DUE_LABELS)
    fields["total_quantity"] = find_checked(lines, TOTAL_QUANTITY_LABELS, normalize_amount)
    fields["amount_in_words"] = find_checked(lines, AMOUNT_IN_WORDS_LABELS, normalize_words)
    if not fields["amount_in_words"]:
        fields["amount_in_words"] = find_words_line(lines)
    if not fields["subtotal"]:
        fields["subtotal"] = find_amount_next_to_word(lines, "amount")    # a line saying only "AMOUNT  131500"

    # Many bills print these amounts only in the "TOTAL" row of the items table (no "Value excl. Tax"
    # label at the top). That row is part of the bill's header data, so an empty amount is taken from it.
    totals = extract_totals_row(lines)
    pairs = [
        ("subtotal", "amount"),                # Value excl. Tax  <- TOTAL row, Value excl. Tax column
        ("tax", "sales_tax"),                  # Sales Tax        <- TOTAL row, Sales Tax column
        ("total_due", "amount_incl_tax"),      # Total incl. Tax  <- TOTAL row, Value incl. Tax column
        ("total_quantity", "quantity"),        # Total Quantity   <- TOTAL row, Quantity column
    ]
    for field, column in pairs:
        if not fields[field] and totals.get(column):
            fields[field] = totals[column]
    return fields


# =====================================================================================
# 4. Find a value by its label
# =====================================================================================

def find_checked(lines, labels, clean):
    """Look on the label's line, to its right and below it; return the first value that clean() accepts.

    One OCR line can hold two labels with '|' between them ('NTN:3799596|STRN:2400379959616'),
    so every piece of the line is checked on its own.
    """
    for line in lines:
        for piece in line["text"].split("|"):
            piece = piece.strip()
            for label in labels:
                label = label.lower()
                if not piece.lower().startswith(label):
                    continue
                candidates = [
                    value_after_label(piece, label),
                    value_to_the_right(lines, line),
                    value_below(lines, line),
                ]
                for candidate in candidates:
                    value = clean(candidate)
                    if value:
                        return value

    # Nothing found: OCR sometimes joins a label to the text before it
    # ('149-Cotton Exchange Building Karachi Invoice #' with '3162-23' to its right).
    for line in lines:
        for label in labels:
            if line["text"].lower().strip().endswith(label.lower()):
                value = clean(value_to_the_right(lines, line))
                if value:
                    return value
    return None


def find_amount(lines, labels):
    """Money field: label by label, from the bottom of the page up; the rightmost number wins."""
    for label in labels:
        label = label.lower()
        for line in reversed(lines):
            if not line["text"].lower().startswith(label):
                continue
            candidates = [
                value_far_right(lines, line),
                value_after_label(line["text"], label),
                value_below(lines, line),
            ]
            for candidate in candidates:
                if candidate and "%" in candidate:     # '18 %' is the rate, not the amount
                    continue
                if candidate and is_registration_number(candidate):
                    continue                           # '03-00-4151-741-19' is a tax number, not an amount
                amount = normalize_amount(candidate)
                if amount:
                    return amount
    return None


def find_amount_next_to_word(lines, word):
    """From the bottom up: a line that says only this word ('AMOUNT'), with the amount right of it on the same row.

    Only the same row: below the "AMOUNT" heading of the items table is the first item, not a total.
    """
    for line in reversed(lines):
        if line["text"].lower().strip(" :") == word:
            value = value_far_right(lines, line)
            if value and "%" not in value:
                amount = normalize_amount(value)
                if amount:
                    return amount
    return None


def find_supplier_name(lines):
    """1. a label such as "Supplier's Name"   2. the "Supplier's Details" block   3. the first clear line."""
    name = find_checked(lines, VENDOR_NAME_LABELS, normalize_name)
    if name:
        return name
    name = normalize_name(block_value(find_supplier_block(lines), 0))
    if name:
        return name
    vendor_line = find_vendor_line(lines)
    if vendor_line:
        return vendor_line["text"]
    return None


def find_supplier_address(lines):
    """1. the 2nd line of the "Supplier's Details" block   2. the line under the supplier's name."""
    address = normalize_address(block_value(find_supplier_block(lines), 1))
    if address:
        return address
    vendor_line = find_vendor_line(lines)
    if vendor_line:
        return normalize_address(value_below(lines, vendor_line))
    return None


def find_vendor_line(lines):
    """The first clear line at the top that is not a heading like 'SALES TAX INVOICE'
    and not a label line like 'Date: 06-07-2026' or 'ST INV NO: ATPL-...'."""
    for line in lines:
        has_long_word = False
        for word in split_words(line["text"].lower()):
            if len(word) >= 4 and word.isalpha():
                has_long_word = True
        if line["score"] >= 0.9 and has_long_word and not is_heading(line["text"]) and not is_label_line(line["text"]):
            return line
    return None


def find_supplier_block(lines):
    """The lines below a 'Supplier's Details' heading, in the same column (the customer's block is beside it),
    from top to bottom. "SUPPLIER'S NAME & ADDRESS" counts too, also when OCR misreads it ("SUPPUER'S ...")."""
    for line in lines:
        text = line["text"].lower().strip()
        is_block_heading = starts_with_any(text, SUPPLIER_BLOCK_LABELS) or (text.startswith("sup") and "address" in text)
        if not is_block_heading:
            continue
        width = line["box"][2] - line["box"][0]
        block = []
        for other in lines:
            below = other["box"][1] > line["box"][1]
            same_column = abs(left_x(other) - left_x(line)) <= width / 2
            if below and same_column:
                block.append(other)
        block.sort(key=top_y)
        return block
    return []


def block_value(block, position):
    """'Acdress: D-123/B, SITE' -> 'D-123/B, SITE': the line at that position of the block, without its label."""
    if position >= len(block):
        return None
    text = block[position]["text"]
    if ":" in text:
        return text.split(":", 1)[1].strip()
    return text.strip()


def is_label_line(text):
    """True when the line starts with one of the labels above, followed by ':' '#' or a value ('Date: 06-07-2026')."""
    text = text.lower().strip()
    for labels in ALL_LABELS:
        for label in labels:
            next_character = text[len(label):len(label) + 1]
            if text.startswith(label) and (next_character == "" or not next_character.isalpha()) and has_digit(text):
                return True
    return False


def is_heading(text):
    """True for big title words such as 'SALES TAX INVOICE' or 'DIGITAL'."""
    text = text.lower()
    for word in NOT_A_NAME:
        if word in text:
            return True
    return False


def find_words_line(lines):
    """No 'Amount in words' label: a line such as 'FIFTY-THREE THOUSAND ONE HUNDRED ONLY'."""
    for line in lines:
        text = line["text"].lower()
        has_amount_word = "thousand" in text or "hundred" in text or "lakh" in text
        if has_amount_word and text.rstrip(" .").endswith("only"):
            return normalize_words(line["text"])
    return None


def find_currency(lines):
    """PKR, unless the bill mentions US dollars."""
    for line in lines:
        text = line["text"].lower()
        if "usd" in text or "$" in text:
            return "USD"
    return "PKR"


# =====================================================================================
# 5. Where is the value? (on the label's line, to its right, or below it)
# =====================================================================================

def value_after_label(text, label):
    """'Invoice #: 261' with label 'invoice #' -> '261'. None when nothing comes after the label."""
    if not text.lower().startswith(label):
        return None
    value = text[len(label):].strip(" :#.")
    return value or None


def lines_to_the_right(lines, label_line):
    """The lines on the label's row to the right of the label, from left to right.

    OCR boxes can overlap a little ('Invoice #' ends at x=200, '335' starts at x=195),
    so a line counts when it starts after the label's middle.
    """
    found = []
    for line in lines:
        if line is label_line:
            continue
        if line["box"][0] > middle_x(label_line) and same_row(label_line["box"], line["box"]):
            found.append(line)
    found.sort(key=left_x)
    return found


def value_to_the_right(lines, label_line):
    """The text of the nearest line to the right of the label, on the same row."""
    found = lines_to_the_right(lines, label_line)
    if not found:
        return None
    return found[0]["text"]


def value_far_right(lines, label_line):
    """The text of the last line on the label's row (where totals usually are)."""
    found = lines_to_the_right(lines, label_line)
    if not found:
        return None
    return found[-1]["text"]


def value_below(lines, label_line):
    """The text of the nearest line under the label, overlapping it sideways."""
    label_box = label_line["box"]
    height = label_box[3] - label_box[1]
    best = None
    for line in lines:
        box = line["box"]
        is_below = (box[1] + box[3]) / 2 > label_box[3]
        is_close = box[1] - label_box[3] < 3 * height
        overlaps = box[0] < label_box[2] and box[2] > label_box[0]
        if is_below and is_close and overlaps:
            if best is None or box[1] < best["box"][1]:
                best = line
    if best is None:
        return None
    return best["text"]


# =====================================================================================
# 6. Clean a value, or say that it is not one (return None)
# =====================================================================================

def normalize_code(text):
    """Keep a code such as '0545475-1' or 'BP-CI-0007'. A code has at least one digit.

    'NO:4265683-4' -> '4265683-4' (a short word left over from the same label).
    'GST #: 1206-...' or 'DATED: 22/07/2026' -> None: that is the next label, so OCR missed the real value.
    A date is never a code.
    """
    if not text or not has_digit(text):
        return None

    # A label in front ('NO:' or 'GST #:'): letters, spaces and dots, then ':' or '#'.
    end = 0
    while end < len(text) and (is_letter(text[end]) or text[end] in " ."):
        end += 1
    if 0 < end < len(text) and text[end] in ":#":
        if count_letters(text[:end]) >= 3:
            return None                        # a real label of its own: the next field, not our value
        text = text[end + 1:]

    text = cut_at(text, "|,")                  # 'E57...,NTN: 434' -> keep the part before the next label
    text = text.strip(" :#.：")
    text = drop_no_word(text)                  # 'NO. 02-04-5605-004-46' -> '02-04-...'
    if starts_with_two_words(text):
        return None                            # 'STN L2-34-...' or 'Example Buyer ...': words, not a code
    if not has_digit(text) or normalize_date(text):
        return None
    return text


def drop_no_word(text):
    """'NO. 02-04-5605' or 'no 123' -> the text after the word 'no'."""
    if text[:2].lower() != "no":
        return text
    rest = text[2:]
    if rest.startswith(".") and rest[1:2].isspace():
        rest = rest[1:]
    if rest[:1].isspace():
        return rest.lstrip()
    return text


def starts_with_two_words(text):
    """True for 'STN L2-34' or 'Example Buyer': a word of 3+ letters (maybe a dot), a space, another letter."""
    end = 0
    while end < len(text) and is_letter(text[end]):
        end += 1
    if end < 3:
        return False
    if text[end:end + 1] == ".":
        end += 1
    after = end
    while after < len(text) and text[after].isspace():
        after += 1
    return end < after < len(text) and is_letter(text[after])


def normalize_name(text):
    """A company name: words with letters, not a heading and not the next label ('Buyer's Name ...')."""
    text = (text or "").strip(" :.-")
    if count_letters(text) < 3 or is_heading(text) or starts_with_any(text.lower(), NEXT_LABEL_WORDS):
        return None
    if text[:1].isdigit():
        return None                            # '13A Block H ...' is an address, not a name
    return text


def normalize_po(text):
    """A PO number is one word: '219975 DC-1678' -> '219975' (the DC number printed next to it is dropped)."""
    code = normalize_code(text)
    if not code:
        return None
    return code.split()[0]


def normalize_ntn(text):
    """A supplier NTN: a code with 7 to 13 digits ('0545475-1', 'NTN.4239905'), and not our own NTN."""
    code = normalize_code(text)
    if not code:
        return None
    code = code.split()[0]                     # '6288073-7 STRN# 4240117230371' -> '6288073-7'
    digits = only_digits(code)
    if len(digits) < 7 or len(digits) > 13 or is_buyer_number(code):
        return None
    return code


def normalize_strn(text):
    """A supplier STRN / GST No.: 11 to 13 digits ('32-77-8761-929-79'), and not our own STRN.

    An amount such as 'GST: 17,712.00' has too few digits, so it is skipped.
    """
    code = normalize_code(text)
    if not code:
        return None
    digits = only_digits(code)
    if len(digits) < 11 or len(digits) > 13 or is_buyer_number(code):
        return None
    return code


def is_registration_number(text):
    """True for a tax number such as 'GST: 03-00-4151-741-19': a digit, '-' and a digit. An amount never has that."""
    for position in range(1, len(text) - 1):
        if text[position] == "-" and text[position - 1].isdecimal() and text[position + 1].isdecimal():
            return True
    return False


def is_buyer_number(code):
    """True for our own NTN / STRN (BUYER_TAX_NUMBERS in .env). '7654321-9' matches '7654321'.

    OCR sometimes reads 1 as L or I, and 0 as O ('L9-99-9999-999-99'), so those letters count as digits here.
    """
    for wrong, right in (("L", "1"), ("l", "1"), ("I", "1"), ("O", "0"), ("o", "0")):
        code = code.replace(wrong, right)
    digits = only_digits(code)
    for buyer in config.BUYER_TAX_NUMBERS:
        if digits.startswith(buyer) or buyer.startswith(digits):
            return True
    return False


def normalize_address(text):
    """Keep text that looks like an address, not a heading such as 'SALES TAX INVOICE'."""
    if not text or len(text) < 10 or is_heading(text):
        return None
    return text.strip()


def normalize_date(text):
    """Turn '13/07/2026' or 'July 08, 2026' into '2026-07-13'. Return None if it is not a date."""
    if not text:
        return None
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(text.strip(), date_format).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def normalize_amount(text):
    """Turn 'PKR 12,500.00' into '12500.00' (the last number of the text). None if there is no number."""
    if not text:
        return None
    numbers = find_numbers(text)
    if not numbers:
        return None
    return numbers[-1].replace(",", "")


def normalize_percent(text):
    """Turn '18 %' into '18'. Return None if there is no number with a percent sign."""
    text = text or ""
    for start in range(len(text)):
        if not text[start].isdecimal():
            continue
        end = read_number(text, start, commas=False)
        after = end
        while after < len(text) and text[after].isspace():
            after += 1
        if after < len(text) and text[after] == "%":
            return text[start:end]
    return None


def normalize_rate(text):
    """A sales tax rate: '18 %' -> '18'. More than 30 % is not a tax rate ('100% COTTON')."""
    rate = normalize_percent(text)
    if rate is None or float(rate) > 30:
        return None
    return rate


def normalize_words(text):
    """Keep text that looks like an amount written in words, without its label in front:
    'Totall in Words One Hundred ... Only.' -> 'One Hundred ... Only.'"""
    if not text or count_letters(text) < 10:
        return None
    text = text.strip()
    position = text.lower().find("in words")
    if 0 <= position <= 20:
        text = text[position + len("in words"):].strip(" :.-")
    return text or None


# =====================================================================================
# 7. Line items: the rows of the items table
#
#    a. Put OCR lines that sit at the same height into rows.
#    b. Find the header row: it has a "Qty" or "Quantity" word. Rows right above or below it
#       without any digit belong to the header too ("Value" above "Excluded").
#    c. Every header word becomes a column (its middle x), named by COLUMN_RULES ("Rate" -> rate).
#    d. Every row under the header, until a "Total" row, is one line item: each OCR line goes
#       to the column whose middle is nearest. A row without quantity or amount is the second
#       line of the item above (a description written on two lines).
# =====================================================================================

# Header words -> column. The first rule that matches wins, so the order matters.
# Each rule: (column, text found anywhere in the header, words that must stand on their own).
# "^%" means: the header starts with "%".
# "further" and "disc" columns are recognised only so that their numbers do not land in
# another column; they are not kept (the form has no such line columns).
COLUMN_RULES = [
    # Value incl. Tax ("Total Indl." = OCR of "Incl.")
    ("amount_incl_tax", ["incl", "including", "line total", "val inc", "value inc", "total in"], []),
    # Sales Tax (before the plain "amount" rule)
    ("sales_tax", ["st amount", "tax amount"], []),
    # Value excl. Tax ("Ex. Tax"; "AMOUNT Ed. GST" = OCR of "Excl.")
    ("amount", ["excl", "exclusive", "excluded", "amount"], ["ex", "exc"]),
    # Tax % (not "Sale Tax 18%", that is the tax amount)
    ("tax_rate", ["rate of", "st rate", "tax rate", "tax%", "tax %", "^%"], []),
    # (not kept: further / other tax columns)
    ("further_tax", ["further", "other"], []),
    # Sales Tax ("S.T Value", "G.S.T")
    ("sales_tax", ["sales tax", "sale tax", "gst", "g.st", "gs.t", "g.s.t", "tax"], ["st", "s.t"]),
    ("discount", ["disc"], []),                                       # (not kept)
    ("quantity", ["qty", "quantity", "quanity"], []),                 # Quantity (misreads: see column_name)
    ("rate", ["rate", "price"], []),                                  # Rate
    ("hs_code", ["hs", "h.s"], []),                                   # HS Code
    ("uom", ["uom", "unit"], []),                                     # UOM
    ("description", ["desc", "item", "goods", "particular", "product"], []),   # Description
    ("amount", ["value"], []),                                        # Value excl. Tax
    ("amount_incl_tax", ["total"], []),                               # Value incl. Tax
]
NUMBER_COLUMNS = ("quantity", "rate", "amount", "tax_rate", "sales_tax", "further_tax", "discount", "amount_incl_tax")

# The header row of the items table has one of these words, or a word that looks like "quantity"
# (OCR misreads it: "Ouantity", "Qsantity", "Quantlty").
QUANTITY_WORDS = ["qty", "qnty", "quantity", "quanity"]


def is_quantity_word(word):
    return word in QUANTITY_WORDS or looks_like(word, "quantity")


def has_quantity_word_in(text):
    """True for "Qty", "Quantity" and OCR misreads: "Q.antity", "Q. antity", "Cu antity", "Qsantity Number"."""
    text = text.lower()
    for word in split_words(text.replace(".", "")):
        if is_quantity_word(word):
            return True
    for word in text.split():
        joined = word.replace(".", "")
        if is_quantity_word(joined):
            return True
    return is_quantity_word(text.replace(".", "").replace(" ", ""))


def extract_line_items(lines):
    """Return the line items of one page: [{"description": ..., "quantity": ..., ...}, ...]."""
    rows, columns = find_table(lines)
    if not rows:
        return []

    items = []
    for row in rows:
        if is_total_row(row):
            break                                          # the totals row ends the table
        item = read_row(row, columns)
        if not item or is_empty_table_row(item):
            continue                                       # an empty printed row: "7   0.00   0.00   0.00"

        has_quantity_or_amount = is_positive(item.get("quantity")) or is_positive(item.get("amount"))
        has_money = is_positive(item.get("amount")) or is_positive(item.get("amount_incl_tax"))
        if items and not has_quantity_or_amount:
            join_with_item_above(items[-1], item)          # a second line of the item above
        elif has_money or (has_quantity_or_amount and item.get("description")):
            items.append(item)
        # else: a lone number such as a serial number, not an item

    result = []
    for item in items:
        fix_item(item)
        row = {}
        for key in LINE_FIELDS:                            # only the columns of the form, in its order
            row[key] = item.get(key, "")
        result.append(row)
    return result


def extract_totals_row(lines):
    """The bill's "TOTAL" row under the items table, read column by column: {"amount": "989", ...}."""
    rows, columns = find_table(lines)
    if not rows:
        return {}
    for row in rows:
        if is_total_row(row):
            totals = read_row(row, columns)
            totals.pop("description", None)                # the word "TOTAL" itself
            fix_item(totals)
            return totals
    return {}


def find_table(lines):
    """The rows under the table's header row, and the table's columns. (None, None) when the page has no table."""
    text_lines = []
    for line in lines:
        if line["text"].strip():
            text_lines.append(line)
    rows = group_rows(text_lines)

    header = find_header(rows)
    if not header:
        return None, None
    first, last = header
    columns = build_columns(rows[first:last + 1])
    if not columns:
        return None, None
    return rows[last + 1:], columns


def group_rows(lines):
    """Lines whose middles are close in height form one row (top to bottom, left to right)."""
    heights = []
    for line in lines:
        heights.append(line["box"][3] - line["box"][1])
    heights.sort()
    if not heights:
        heights = [20]
    gap = heights[len(heights) // 2] * 0.6        # a bit more than half a normal line height

    rows = []
    for line in sorted(lines, key=middle_y):
        if rows and abs(middle_y(line) - middle_y(rows[-1][0])) < gap:
            rows[-1].append(line)
        else:
            rows.append([line])
    for row in rows:
        row.sort(key=middle_x)
    return rows


def row_text(row):
    """All the text of one row, in small letters."""
    texts = []
    for line in row:
        texts.append(line["text"])
    return " ".join(texts).lower()


def is_total_row(row):
    """True for the "TOTAL" row under the items: a word that starts with "total", or "Totai" (OCR of "Total")."""
    text = row_text(row)
    if has_word(text, "total", whole=False):
        return True
    for word in split_words(text):
        if looks_like(word, "total"):
            return True
    return False


def find_header(rows):
    """(first, last) index of the header rows: the row with a "Qty" word and the word rows right around it."""
    for index, row in enumerate(rows):
        has_quantity_word = False
        for line in row:
            if has_quantity_word_in(line["text"]):
                has_quantity_word = True
        if has_quantity_word:
            first = index
            last = index
            if first > 0 and is_word_row(rows[first - 1]):
                first -= 1
            if last + 1 < len(rows) and is_word_row(rows[last + 1]):
                last += 1
            return first, last

    # No "Qty" word (OCR read "Pcs" as "Pas"): the first word row that names 3 or more different columns.
    for index, row in enumerate(rows):
        names = []
        for line in row:
            name = column_name(line["text"])
            if name and name not in names:
                names.append(name)
        if len(names) >= 3 and is_word_row(row):
            return index, index
    return None


def is_word_row(row):
    """True for a header row: words only, or words with a stray plain number ("UM Unit  UM Rate  Amount  4").

    A piece such as "@18%" or "12.50" still means it is not a header row.
    """
    stray_numbers = 0
    for line in row:
        text = line["text"].strip()
        if not has_digit(text):
            continue
        if not (text.isdecimal() and len(text) <= 6):
            return False
        stray_numbers += 1
    return stray_numbers * 2 < len(row)


def build_columns(header_rows):
    """One column per header word; words written under each other join one column."""
    columns = []
    for row in header_rows:
        for line in row:
            x = middle_x(line)
            column = column_at(columns, x)
            if column:
                column["label"] += " " + line["text"]
            else:
                columns.append({"label": line["text"], "left": line["box"][0], "right": line["box"][2], "x": x})

    has_quantity = False
    for column in columns:
        column["name"] = column_name(column["label"])
        if column["name"] == "quantity":
            has_quantity = True

    # A table without a "Qty" column often counts in "Pcs" (pieces).
    if not has_quantity:
        for column in columns:
            if column["name"] is None and has_word(column["label"].lower(), "pcs"):
                column["name"] = "quantity"

    named_columns = []
    for column in columns:
        if column["name"]:
            named_columns.append(column)
    return named_columns


def column_at(columns, x):
    """The column that already covers position x, or None."""
    for column in columns:
        if column["left"] <= x <= column["right"]:
            return column
    return None


def column_name(label):
    """'Value Excluded' -> 'amount', 'Qty' -> 'quantity' (see COLUMN_RULES)."""
    label = " ".join(label.lower().split())         # one space between words: "Tax  %" -> "tax %"
    for name, pieces, words in COLUMN_RULES:
        for piece in pieces:
            if piece == "^%" and label.startswith("%"):
                return name
            if piece != "^%" and piece in label:
                return name
        for word in words:
            if has_word(label, word):
                return name
    if has_quantity_word_in(label):
        return "quantity"                           # "Qsantity Number": OCR misread "Quantity"
    return None


def read_row(row, columns):
    """One table row -> {"description": "...", "quantity": "824", ...}."""
    item = {}
    for line in row:
        name = nearest_column(columns, line)["name"]
        if name in NUMBER_COLUMNS:
            value = normalize_amount(line["text"]) or ""
        else:
            value = line["text"].strip()
        if not value:
            continue
        if name == "description":
            item[name] = (item.get(name, "") + " " + value).strip()   # several pieces join into one text
        else:
            item[name] = value
    return item


def nearest_column(columns, line):
    """The column whose middle is closest to the middle of this line."""
    best = columns[0]
    for column in columns:
        if abs(column["x"] - middle_x(line)) < abs(best["x"] - middle_x(line)):
            best = column
    return best


def is_empty_table_row(item):
    """A printed but empty row of the table: no number above 0, and no text other than a serial number."""
    for name, value in item.items():
        if name in NUMBER_COLUMNS:
            if is_positive(value):
                return False
        elif value.strip(" .0123456789\t\n\r\f\v"):        # anything but a serial number such as "7."
            return False
    return True


def join_with_item_above(above, item):
    """Add the pieces of a second table line to the item above: text is appended, empty numbers are filled."""
    for name, value in item.items():
        if name in ("description", "hs_code", "uom"):
            above[name] = (above.get(name, "") + " " + value).strip()
        elif not above.get(name):
            above[name] = value


def fix_item(item):
    """Repair the usual OCR mistakes in one line item, using quantity x rate = amount as the check."""
    # "4819.1000MATT LAMINATE" in the HS code column: the code, then the description.
    code, rest = split_hs_code(item.get("hs_code", ""))
    if code:
        item["hs_code"] = code
        item["description"] = (rest + " " + item.get("description", "")).strip()

    # "1 Self Adhesive Sticker": drop the serial number in front of the description.
    item["description"] = drop_serial_number(item.get("description", ""))

    # A comma read instead of a dot makes a number 1000 times too big ("12,397.000" -> "12397000").
    quantity = to_number(item.get("quantity"))
    rate = to_number(item.get("rate"))
    amount = to_number(item.get("amount"))
    if quantity and rate and amount:
        if abs(quantity * rate * 1000 - amount) <= 1:
            item["amount"] = f"{amount / 1000:.2f}"
        elif abs(quantity / 1000 * rate - amount) <= 1:
            item["quantity"] = f"{quantity / 1000:g}"
    amount = to_number(item.get("amount"))
    total = to_number(item.get("amount_incl_tax"))
    if amount and total and total > amount * 100:
        total = total / 1000
        item["amount_incl_tax"] = f"{total:.2f}"

    # A "total incl. tax" smaller than the amount is really the sales tax.
    if amount and total and total < amount:
        if not item.get("sales_tax"):
            item["sales_tax"] = item["amount_incl_tax"]
        item["amount_incl_tax"] = ""
        total = None

    # When the table has no sales tax column, it is the difference between the two values.
    if not item.get("sales_tax") and amount and total and total > amount:
        item["sales_tax"] = f"{total - amount:.2f}"


def split_hs_code(text):
    """'4819.1000MATT LAMINATE' -> ('4819.1000', 'MATT LAMINATE'). ('', '') when it does not start like that."""
    if len(text) < 7 or not text[:4].isdecimal() or text[4] != ".":
        return "", ""
    end = 5
    while end < len(text) and end < 9 and text[end].isdecimal():
        end += 1
    rest = text[end:].lstrip()
    if end < 7 or not has_letter(rest):
        return "", ""
    return text[:end], rest


def drop_serial_number(text):
    """'1 Self Adhesive Sticker' -> 'Self Adhesive Sticker' (1 to 3 digits, a space, then a letter)."""
    end = 0
    while end < len(text) and text[end].isdecimal():
        end += 1
    after = end
    while after < len(text) and text[after].isspace():
        after += 1
    if 1 <= end <= 3 and end < after < len(text) and is_letter(text[after]):
        return text[after:]
    return text


# =====================================================================================
# 8. Small text helpers
# =====================================================================================

def left_x(line):
    return line["box"][0]


def top_y(line):
    return line["box"][1]


def middle_x(line):
    return (line["box"][0] + line["box"][2]) / 2


def middle_y(line):
    return (line["box"][1] + line["box"][3]) / 2


def same_row(box_a, box_b):
    """True when two boxes sit on the same text row."""
    middle_a = (box_a[1] + box_a[3]) / 2
    middle_b = (box_b[1] + box_b[3]) / 2
    height = box_a[3] - box_a[1]
    return abs(middle_a - middle_b) < height / 2


def has_digit(text):
    for character in text:
        if character.isdigit():
            return True
    return False


def count_letters(text):
    count = 0
    for character in text:
        if character.isalpha():
            count += 1
    return count


def is_letter(character):
    """A to Z or a to z."""
    return character.isascii() and character.isalpha()


def has_letter(text):
    """True when the text has at least one letter A to Z or a to z."""
    for character in text:
        if is_letter(character):
            return True
    return False


def looks_like(word, target):
    """True when word is target with a few letters misread ("qsantity", "totai") or 1 letter missing ("qantity").

    Long words (8+ letters) may have 2 misread letters, short words only 1 ("metal" is not "total").
    """
    if len(word) == len(target) - 1:
        for position in range(len(target)):
            if target[:position] + target[position + 1:] == word:
                return True
        return False
    if len(word) != len(target):
        return False
    wrong = 0
    for letter, right_letter in zip(word, target):
        if letter != right_letter:
            wrong += 1
    if len(target) >= 8:
        return wrong <= 2
    return wrong <= 1


def starts_with_any(text, beginnings):
    """True when text starts with one of the beginnings."""
    for beginning in beginnings:
        if text.startswith(beginning):
            return True
    return False


def is_word_character(character):
    return character.isalnum() or character == "_"


def split_words(text):
    """'Qty (Kg.)' -> ['Qty', 'Kg']: the words of a text, without the signs between them."""
    words = []
    word = ""
    for character in text:
        if is_word_character(character):
            word += character
        else:
            if word:
                words.append(word)
            word = ""
    if word:
        words.append(word)
    return words


def has_word(text, word, whole=True):
    """True when word stands on its own in text ('s.t' in 's.t value', not in 'first').

    whole=False: the word only has to start there ('total' in 'totals').
    """
    start = text.find(word)
    while start != -1:
        end = start + len(word)
        free_before = start == 0 or not is_word_character(text[start - 1])
        free_after = end == len(text) or not is_word_character(text[end])
        if free_before and (free_after or not whole):
            return True
        start = text.find(word, start + 1)
    return False


def only_digits(text):
    """'32-77-8761' -> '32778761'."""
    digits = ""
    for character in text:
        if character.isdecimal():
            digits += character
    return digits


def find_numbers(text):
    """'Qty 1,250 @ 10.50' -> ['1,250', '10.50']."""
    numbers = []
    position = 0
    while position < len(text):
        if text[position].isdecimal():
            end = read_number(text, position)
            number = text[position:end]
            dots = number.count(".")
            if dots > 1:
                number = number.replace(".", ",", dots - 1)     # "369.201.35" -> "369,201.35"
            numbers.append(number)
            position = end
        else:
            position += 1
    return numbers


def read_number(text, start, commas=True):
    """Where the number that starts at text[start] ends: digits (and commas), then maybe '.' and digits."""
    end = start
    while end < len(text) and (text[end].isdecimal() or (commas and text[end] == ",")):
        end += 1
    # "369.201.35": OCR read the thousands comma as a dot. A dot, 3 digits and then another dot
    # is a thousands separator, so the number goes on.
    while commas and text[end:end + 1] == "." and len(text[end + 1:end + 4]) == 3 \
            and text[end + 1:end + 4].isdecimal() and text[end + 4:end + 5] == ".":
        end += 4
        while end < len(text) and (text[end].isdecimal() or text[end] == ","):
            end += 1
    if end + 1 < len(text) and text[end] == "." and text[end + 1].isdecimal():
        end += 1
        while end < len(text) and text[end].isdecimal():
            end += 1
    return end


def cut_at(text, signs):
    """The text before the first of these signs: cut_at('E57,NTN', '|,') -> 'E57'."""
    for position in range(len(text)):
        if text[position] in signs:
            return text[:position]
    return text


def to_number(text):
    """'12.5' -> 12.5; anything else -> None."""
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def is_positive(text):
    """True for a number bigger than 0 ("0.00" and empty are not)."""
    number = to_number(text)
    return number is not None and number > 0
