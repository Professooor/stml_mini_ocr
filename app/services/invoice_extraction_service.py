from datetime import datetime

from app import config


# ---------- 1. The fields of the form, in the form's order ----------

HEADER_FIELDS = (
    "vendor_name",
    "supplier_ntn",
    "supplier_strn",
    "supplier_address",
    "invoice_number",
    "invoice_date",
    "fbr_invoice_number",
    "po_number",
    "currency",
    "subtotal",
    "tax",
    "total_due",
    "sales_tax_rate",
    "discount",
    "further_tax",
    "total_quantity",
)

LINE_FIELDS = (
    "po_number",
    "grn_number",
    "description",
    "hs_code",
    "uom",
    "quantity",
    "rate",
    "amount",
    "tax_rate",
    "sales_tax",
    "amount_incl_tax",
)


# ---------- 2. The labels printed before each value, in the form's order ----------

# Form field: Supplier Name
SUPPLIER_NAME_LABELS = ["supplier's name with address", "supplier name with address", "seller's name with address",
                        "supplier's name", "supplier name", "suppliers name", "seller's name", "seller name",
                        "vendor name"]
# Form field: Supplier Address (the heading above the supplier's address block)
SUPPLIER_ADDRESS_LABELS = ["supplier's details", "supplier details", "supplier info", "seller's details",
                           "seller details", "seller info", "seller's particulars", "seller particulars",
                           "supplier's particulars", "supplier particulars", "seller information", "supplier information",
                           "supplier's name with address", "supplier name with address",
                           "seller's name with address", "seller name with address",
                           "supplier's information", "seller's information"]
# Form field: Supplier NTN
SUPPLIER_NTN_LABELS = ["ntn number", "ntn no.", "ntn no", "ntn #", "ntn#", "ntn/cnic", "ntn / cnic", "ntn /cnic",
                       "ntn/ cnic", "ntn.", "ntn:", "ntn", "n.t.n.", "n.t.n no", "n.t.n", "national tax no",
                       "national tax number", "national tax", "cnic/ntn", "cnic no", "cnic #", "cnic",
                       "strn: ntn", "strn:ntn", "our ntn", "supplier ntn", "seller ntn", "pntn", "(pntn"]
# Form field: Supplier STRN
SUPPLIER_STRN_LABELS = ["sales tax registration", "sales tax reg", "sales taxreg", "salestax reg", "salestaxreg",
                        "sale: tax reg", "sales tax no", "s.t.reg.no", "s.t.reg no", "s.tax.reg no", "s.tax reg no", "s.tax no", "registration no",
                        "sales tax #", "st registration", "st reg", "s/t reg", "s.t.r.n", "strn", "stn", "gst",
                        "cst:", "our strn", "sales tax regn", "s.t regn",
                        "our gst no",
                        "supplier s.tax registration no"]

# Form field: Invoice Number
INVOICE_NUMBER_LABELS = ["invoice number", "invoice no.:", "invoice no.", "invoice no:", "invoice no", "invoice #:",
                         "invoice #", "invoice#:", "invoice#", "invoice: #", "invoice:",
                         "stinv no", "st inv no", "gst inv no", "gst inv", "c inv",
                         "inv no.", "inv no", "inv. no", "inv.#", "inv # :", "inv #", "inv#",
                         "serial no :", "serial no", "bill no :", "bill no", "bill #",
                         "involce no", "invaice no", "invaice #", "imvoice #",
                         "sales tax invoice no", "sales tax invoice #", "sales tax invoice#", "salestaxinvoice#",
                         "sales tax involce no", "serial #:", "serial#:",
                         "commercial inv. no", "bill & sales tax invoice no", "bill/sales tax invoice no"]
INVOICE_NUMBER_REF_LABELS = ["ref no", "ref. no", "ref #"]
# Form field: Invoice Date
INVOICE_DATE_LABELS = ["invoice date", "sale invoice date", "sales invoice date", "dale", "involce date", "inveice date", "invaice date", "dated", "date",
                       "fbr syn date",
                       "invoicc date",
                       "d.c date",
                       "p.o date"]
# Form field: FBR Invoice Number
FBR_INVOICE_NUMBER_LABELS = ["fbr invoice #", "fbr invoice no", "fbr invoice", "fbrinvoice", "fbr lnvoice", "fbr inv",
                             "fbr #", "fbr no", "fer inv", "feir inv", "ferinv", "pral invoice #", "irn",
                             "digital invoice", "digita! invoice", "pral invoice number", "pralinvoice number"]
# Form field: PO Number
PO_NUMBER_LABELS = ["purchase order", "po number", "p.o. no", "p.o no", "po. no", "po no", "p o no", "p.o. #",
                    "p.o #", "p.o.#", "po #", "po#", "po.#", "po ref", "p/o", "party po", "customer po", "po-",
                    "contract #", "contract no",
                    "doc no. po no",
                    "buyer's order no", "buyers order no", "buyer's order na", "buyers order na",
                    "p. o.#", "p. o. #", "p. o #",
                    "po:", "po :", "p.o:", "p.o :", "p.o.:", "p.o. :", "po.no", "p.o.no", "pono", "po num",
                    "p.o number", "p.o. number", "p.o.number", "po.number",
                    "purchase ord", "purch. order", "purch order", "pur. order", "pur order", "puchase order",
                    "purchas order", "purchase oder", "purchse order", "purchase orier",
                    "buyer po", "buyer's po", "buyers po", "your po", "your order no", "customer order no",
                    "client po", "lpo", "l.p.o",
                    "po ", "po+", "por", "pq#", "p0", "p.0", "p o.", "p o #"]
# Line field: GRN Number (one GRN for the whole page, printed, stamped or written by hand on the bill)
GRN_NUMBER_LABELS = ["goods received note", "goods receipt note", "goods receiving note", "goods inward note",
                     "g.r.n.", "g.r.n", "g. r. n", "g r n", "grn"]
# Handwritten GRN that OCR reads wrong: the number must come right after it, as in "GR151563" or "GRO 151234"
GRN_MISREAD_LABELS = ["grip", "gr1p", "gkn", "6rn", "gruip", "grur", "gro", "gru", "gri", "gr", "cru", "6r", "gri1", "gr1", "cr1"]

# Form field: Value excl. Tax
VALUE_EXCL_TAX_LABELS = ["total value excl", "total (excl", "total excl", "value excluding", "value excl", "amount excl",
                         "amount exclusive", "value before tax", "goods value", "sub total", "subtotal", "gross sale",
                         "gross total", "net total", "total (exdl", "total exe", "net amount",
                         "exclusive sales tax value", "exclusive sales taxvalue", "sub-total", "ex. value",
                         "value w/o gst", "value without gst", "value w/o sales tax",
                         "sr#n/a"]
# Form field: Sales Tax
SALES_TAX_LABELS = ["st amount", "st amoust", "sales tax amount", "tax amount", "total sales tax", "total gst", "value of sales tax", "add s. tax",
                    "sales tax @", "sales tax@", "sales tax :", "sales tax:", "sales tax (", "gst (", "s.tax @",
                    "gst:", "gst :", "add: sales tax"]
# Form field: Total incl. Tax
TOTAL_INCL_TAX_LABELS = ["grand total", "amount due", "inclusive sales tax value", "inclusive sales taxvalue", "net tax inclusive value", "net invoice value", "invoice total",
                         "invocie total", "total inc. tax", "total inc.tax", "total (incl", "value tax inclusive",
                         "value including", "value inclusive", "invoice value", "invoice amount", "pending amount", "total amount", "amount payable", "net payable", "g.total", "** total", "total:",
                         "total"]
# Form field: Sales Tax %
SALES_TAX_PERCENT_LABELS = ["sales tax @", "add s. tax", "gst @", "gst (", "sales tax (", "s.tax @", "sales tax rate",
                            "st rate", "sales tax :", "sales tax:", "sale tax", "add: sales tax", "@"]
# Form field: Discount
DISCOUNT_LABELS = ["discount", "total discount", "invoice discount"]
# Form field: Further Tax
FURTHER_TAX_LABELS = ["further tax", "further.tax", "futher tax", "further s.tax", "fur.tax", "fur. tax", "extra tax",
                      "additional tax"]
# Form field: Total Quantity
TOTAL_QUANTITY_LABELS = ["total sold quantity", "total quantity", "total qty"]

# Words of other dates: PO Date, Due Date
NOT_INVOICE_DATE_WORDS = ["po", "p.o", "dc", "due", "delivery", "received", "dispatch", "gate", "grn", "contract",
                          "challan", "order", "expiry", "print"]

ALL_LABELS = [SUPPLIER_NTN_LABELS, SUPPLIER_STRN_LABELS, INVOICE_NUMBER_LABELS, INVOICE_DATE_LABELS,
              FBR_INVOICE_NUMBER_LABELS, PO_NUMBER_LABELS]

NOT_A_NAME = ("invoice", "tax", "sales", "digital", "copy", "challan", "duplicate", "triplicate", "trplicate", "original", "originai",
              "system", "customer", "seller", "buyer", "buver", "sapphire")
BUYER_WORDS = ["buyer", "customer", "purchaser", "bill to", "ship to"]
OWN_COMPANY_WORDS = ["sapphire"]
NEXT_LABEL_WORDS = ["buyer", "buver", "customer", "address", "ntn", "strn"]
NOT_AN_ADDRESS = ["ntn", "strn", "gst", "tel", "phone", "cell", "mobile", "email", "e-mail", "fax", "deals in"]

DATE_FORMATS = [
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d-%m-%y",
    "%d.%m.%Y",
    "%d.%m.%y",
    "%d/%b/%Y",
    "%d/%b/%y",
    "%d-%b-%y",
    "%d-%b-%Y",
    "%d-%B-%Y",
    "%B %d, %Y",
    "%B %d. %Y",
    "%d %b %Y",
    "%d %B %Y",
    "%d %b %y",
    "%b %d, %Y",
    "%m/%d/%Y %I:%M:%S %p",
]


# ---------- 3. The header fields of one page, in the form's order ----------


def extract_fields(lines):
    fields = {}

    # ---------- Supplier ----------
    fields["vendor_name"] = find_supplier_name(lines)
    fields["supplier_ntn"] = find_checked(lines, SUPPLIER_NTN_LABELS, normalize_ntn) \
        or find_after_comma(lines, SUPPLIER_NTN_LABELS, normalize_ntn)
    fields["supplier_strn"] = find_checked(lines, SUPPLIER_STRN_LABELS, normalize_strn) \
        or find_after_comma(lines, SUPPLIER_STRN_LABELS, normalize_strn) \
        or find_after_space(lines, SUPPLIER_STRN_LABELS, normalize_strn)
    fields["supplier_address"] = find_supplier_address(lines)
    if not fields["supplier_address"] or not has_digit(fields["supplier_address"]):
        fields["supplier_address"] = find_office_address(lines) or fields["supplier_address"]

    # ---------- Invoice ----------
    fields["invoice_number"] = find_checked(lines, INVOICE_NUMBER_LABELS, normalize_invoice_number) \
        or find_checked(lines, INVOICE_NUMBER_REF_LABELS, normalize_invoice_number) \
        or find_inv_word(lines) \
        or find_next_to_word_invoice(lines) \
        or find_number_next_to_no(lines)
    fields["invoice_date"] = find_checked(lines, INVOICE_DATE_LABELS, normalize_date)
    fields["fbr_invoice_number"] = find_checked(lines, FBR_INVOICE_NUMBER_LABELS, normalize_code) \
        or find_fbr_number_anywhere(lines)
    fields["fbr_invoice_number"] = add_rest_from_next_line(lines, fields["fbr_invoice_number"])
    fields["po_number"] = find_checked(lines, PO_NUMBER_LABELS, normalize_po) \
        or find_after_space(lines, PO_NUMBER_LABELS, normalize_po)
    fields["currency"] = find_currency(lines)

    # ---------- Amounts ----------
    fields["subtotal"] = find_amount(lines, VALUE_EXCL_TAX_LABELS)
    fields["tax"] = find_amount(lines, SALES_TAX_LABELS) or find_tax_after_rate(lines)
    fields["total_due"] = find_amount(lines, TOTAL_INCL_TAX_LABELS)
    fields["sales_tax_rate"] = find_checked(lines, SALES_TAX_PERCENT_LABELS, normalize_rate)
    fields["discount"] = find_amount(lines, DISCOUNT_LABELS)
    fields["further_tax"] = find_amount(lines, FURTHER_TAX_LABELS)
    fields["total_quantity"] = find_checked(lines, TOTAL_QUANTITY_LABELS, normalize_amount)
    if not fields["subtotal"]:
        fields["subtotal"] = find_amount_next_to_word(lines, "amount")

    totals = extract_totals_row(lines)
    pairs = [
        ("subtotal", "amount"),
        ("tax", "sales_tax"),
        ("total_due", "amount_incl_tax"),
        ("total_quantity", "quantity"),
    ]
    for field, column in pairs:
        if not fields[field] and totals.get(column):
            fields[field] = totals[column]

    if not fields["subtotal"] and fields["tax"] and fields["total_due"]:
        total_line_amount = find_amount(lines, ["total:", "total :"])
        if total_line_amount and abs(to_number(total_line_amount) + to_number(fields["tax"])
                                     - to_number(fields["total_due"])) <= 1:
            fields["subtotal"] = total_line_amount

    if not amounts_add_up(fields):
        found = find_total_row(lines)
        if found:
            total_line, amount, sales_tax, amount_incl_tax = found
            new_fields = dict(fields)
            new_fields["subtotal"], new_fields["tax"], new_fields["total_due"] = amount, sales_tax, amount_incl_tax
            if amounts_add_up(new_fields):
                fields = new_fields

    if not amounts_add_up(fields) or not fields["tax"]:
        fields = amounts_from_line_items(fields, lines)

    if not fields["subtotal"] and fields["tax"] and fields["total_due"]:
        fields = total_before_tax(fields, lines)

    if not amounts_add_up(fields):
        fields = amounts_under_subtotal(fields, lines)

    subtotal, tax, total = to_number(fields["subtotal"]), to_number(fields["tax"]), to_number(fields["total_due"])
    if subtotal and tax and total and abs(subtotal - total) <= 1 and subtotal * 0.01 <= tax < subtotal:
        fields["total_due"] = "%.2f" % (subtotal + tax)

    subtotal, tax = to_number(fields["subtotal"]), to_number(fields["tax"])
    if not fields["sales_tax_rate"] and subtotal and tax:
        fields["sales_tax_rate"] = whole_percent(tax, subtotal) or None
    return fields


def amounts_from_line_items(fields, lines):
    amount = 0
    tax = 0
    for item in extract_line_items(lines):
        amount += to_number(item["amount"]) or 0
        tax += to_number(item["sales_tax"]) or 0
    new_fields = dict(fields)
    new_fields["subtotal"] = "%.2f" % amount
    new_fields["tax"] = "%.2f" % tax
    if amount and tax and amounts_add_up(new_fields):
        return new_fields
    return fields


def total_before_tax(fields, lines):
    amount = 0
    for item in extract_line_items(lines):
        amount += to_number(item["amount"]) or 0
    total = to_number(fields["total_due"])
    if not amount or abs(amount - total) > 1:
        return fields
    new_fields = dict(fields)
    new_fields["subtotal"] = "%.2f" % total
    new_fields["total_due"] = "%.2f" % (total + to_number(fields["tax"]))
    return new_fields


def amounts_under_subtotal(fields, lines):
    subtotal = to_number(fields["subtotal"])
    if not subtotal:
        return fields
    for line in lines:
        if has_letter(line["text"]) or to_number(normalize_amount(line["text"])) != subtotal:
            continue
        under = []
        for other in sorted(lines, key=top_y):
            same_column = other["box"][0] < line["box"][2] and other["box"][2] > line["box"][0]
            if top_y(other) > top_y(line) and same_column and not has_letter(other["text"]):
                under.append(to_number(normalize_amount(other["text"])))
        if len(under) >= 2 and under[0] and under[1] and abs(subtotal + under[0] - under[1]) <= 1:
            new_fields = dict(fields)
            new_fields["tax"] = "%.2f" % under[0]
            new_fields["total_due"] = "%.2f" % under[1]
            return new_fields
    return fields


def amounts_add_up(fields):
    subtotal, tax, total = to_number(fields["subtotal"]), to_number(fields["tax"]), to_number(fields["total_due"])
    if tax is None:
        tax = 0
    if subtotal is None or total is None or tax >= subtotal:
        return False
    further_tax = to_number(fields["further_tax"]) or 0
    discount = to_number(fields["discount"]) or 0
    return abs(subtotal + tax + further_tax - discount - total) <= 1


def find_total_row(lines):
    for line in lines:
        words = split_words(line["text"].lower())
        if not words or len(words) > 3:
            continue
        if words[0] != "total" and not looks_like(words[0], "total"):
            continue
        right = sorted(lines_to_the_right(lines, line), key=lambda other: other["box"][0])
        amounts = []
        for other in right:
            if "%" in other["text"]:
                continue
            amount = normalize_amount(other["text"])
            if to_number(amount):
                amounts.append(amount)
        for position in range(len(amounts) - 2):
            a, b, c = amounts[position], amounts[position + 1], amounts[position + 2]
            if to_number(a) > to_number(b) and abs(to_number(a) + to_number(b) - to_number(c)) <= 1:
                return line, "%.2f" % to_number(a), "%.2f" % to_number(b), "%.2f" % to_number(c)
    return None


# ---------- 4. Find a value by its label ----------


def find_checked(lines, labels, clean):
    for line in lines:
        for piece in line["text"].split("|"):
            piece = piece.strip()
            for label in labels:
                label = label.lower()
                if not piece.lower().startswith(label):
                    continue
                candidates = [value_after_label(piece, label)]
                right = []
                for other in lines_to_the_right(lines, line):
                    if other["text"].strip(" :#"):
                        right.append(other["text"])
                candidates += right[:2]
                candidates.append(value_below(lines, line))
                for candidate in candidates:
                    value = clean(candidate)
                    if value:
                        return value

    for line in lines:
        for label in labels:
            if line["text"].lower().strip().endswith(label.lower()):
                value = clean(value_to_the_right(lines, line))
                if value:
                    return value
    return None


def find_anywhere(lines, labels, clean):
    return find_checked(lines, labels, clean) or find_after_space(lines, labels, clean)


def find_grn_number(lines):
    for line in lines:
        for label in GRN_NUMBER_LABELS:
            after = text_after_word(line["text"], label)
            if after is None:
                continue
            candidates = [after]
            if not has_letter(drop_grn_no_word(after)):
                candidates += [value_to_the_right(lines, line), value_below(lines, line)]
            for candidate in candidates:
                grn = normalize_grn(candidate)
                if grn:
                    return grn

    for line in lines:
        for label in GRN_MISREAD_LABELS:
            grn = normalize_grn(text_after_word(line["text"], label))
            if grn:
                return grn
    return None


def find_tax_after_rate(lines):
    for line in lines:
        text = line["text"].lower().strip()
        percent = text.find("%")
        if percent <= 0 or not text[:percent].replace(".", "").strip().isdecimal():
            continue
        rest = text[percent + 1:].strip()
        if starts_with_any(rest, ["gst", "g.s.t", "sales tax", "s.tax"]):
            amount = normalize_amount(value_far_right(lines, line))
            if amount:
                return amount
    return None


def find_after_comma(lines, labels, clean):
    for line in lines:
        pieces = line["text"].split(",")
        for piece in pieces[1:]:
            piece = piece.strip()
            for label in labels:
                if piece.lower().startswith(label):
                    value = clean(value_after_label(piece, label))
                    if value:
                        return value
    return None


def find_after_space(lines, labels, clean):
    for line in lines:
        words = line["text"].split()
        for position in range(1, len(words)):
            piece = " ".join(words[position:])
            for label in labels:
                if piece.lower().startswith(label):
                    value = clean(value_after_label(piece, label))
                    if value:
                        return value
    return None


def find_amount(lines, labels):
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
            amount = first_amount(candidates)
            if amount:
                return amount

    for label in labels:
        label = label.lower()
        for line in reversed(lines):
            rest = text_after_misread_label(line["text"], label)
            if rest is None:
                continue
            if not only_amount_left(rest):
                continue
            amount = first_amount([value_far_right(lines, line), rest])
            if amount:
                return amount
    return None


def first_amount(candidates):
    for candidate in candidates:
        if candidate and "%" in candidate:
            continue
        if candidate and is_registration_number(candidate):
            continue
        amount = normalize_amount(candidate)
        if amount:
            return amount
    return None


MORE_LABEL_WORDS = ["excl", "exclusive", "excluding", "incl", "inclusive", "including", "tax", "value"]


def only_amount_left(text):
    for word in split_words(text.lower()):
        if word in MORE_LABEL_WORDS:
            return False
    return True


def text_after_misread_label(text, label):
    label_words = split_words(label)
    if len(label_words) < 2 or " ".join(label_words) != label:
        return None
    words = split_words(text.lower())
    if len(words) < len(label_words):
        return None
    misread = 0
    for word, target in zip(words, label_words):
        if word == target:
            continue
        if len(target) <= 2 or not looks_like(word, target):
            return None
        misread += 1
    if misread == 0:
        return None
    position = 0
    lower = text.lower()
    for word in words[:len(label_words)]:
        position = lower.find(word, position) + len(word)
    return text[position:].strip(" :#.") or None


def find_amount_next_to_word(lines, word):
    for line in reversed(lines):
        if line["text"].lower().strip(" :") == word:
            value = value_far_right(lines, line)
            if value and "%" not in value:
                amount = normalize_amount(value)
                if amount:
                    return amount
    return None


def find_supplier_name(lines):
    name = find_checked(lines, SUPPLIER_NAME_LABELS, normalize_labelled_name)
    if name:
        return name
    name = normalize_name(block_value(find_supplier_block(lines), 0))
    if name:
        return name
    vendor_line = find_vendor_line(lines)
    if vendor_line:
        under = value_below(lines, vendor_line)
        if under and is_name_continuation(under):
            if under.lower().startswith(vendor_line["text"].lower()):
                return under
            return vendor_line["text"] + " " + under
        return vendor_line["text"]
    return None


def find_supplier_address(lines):
    block = find_supplier_block(lines)
    address = normalize_address(block_address(block)) \
        or address_on_supplier_side(lines, find_supplier_name(lines)) \
        or normalize_address(block_address_lines(block))
    if address:
        return address
    vendor_line = find_vendor_line(lines)
    if vendor_line:
        under = value_below(lines, vendor_line)
        if under and is_name_continuation(under):
            for line in lines:
                if line["text"] == under:
                    return first_address_line_below(lines, line)
            return None
        return normalize_address(under) or first_address_line_below(lines, vendor_line)
    return None


def find_office_address(lines):
    for line in lines:
        text = line["text"].lower().strip()
        if starts_with_any(text, ["office #", "ofice #", "room #"]) and has_digit(text):
            address = line["text"]
            for word in (" Tel:", " Ph:", " Phone"):
                address = address.split(word)[0]
            return normalize_address(address)
        if text in ("office:", "office"):
            address = first_address_line_below(lines, line)
            if address:
                return address
    return None


COMPANY_WORDS = ["corporation", "limited", "ltd", "pvt", "private", "company", "industries", "enterprises"]


def is_name_continuation(text):
    if has_digit(text):
        return False
    for word in split_words(text.lower()):
        if word in COMPANY_WORDS:
            return True
    return False


def first_address_line_below(lines, name_line):
    below = []
    for line in lines:
        if top_y(line) > top_y(name_line):
            below.append(line)
    below.sort(key=top_y)
    page_right = 0
    for line in lines:
        page_right = max(page_right, line["box"][2])
    for line in below[:6]:
        text = line["text"]
        if ":" in text or "@" in text or not has_digit(text) or not normalize_address(text):
            continue
        if count_letters(text) < 6:
            continue
        overlaps_name = line["box"][0] < name_line["box"][2] and line["box"][2] > name_line["box"][0]
        starts_left_half = line["box"][0] < page_right / 2
        if not overlaps_name and not starts_left_half:
            continue
        height = line["box"][3] - line["box"][1]
        for other in below:
            starts_same = abs(left_x(other) - left_x(line)) <= 15
            just_under = 0 < top_y(other) - top_y(line) <= 1.5 * height
            if starts_same and just_under and ":" not in other["text"] and "@" not in other["text"]:
                text += " " + other["text"]
                break
        return normalize_address(text)
    return None


def address_on_supplier_side(lines, name):
    name_line = None
    for line in lines:
        if name and line["text"].strip() == name:
            name_line = line
            break
    if name_line is None:
        return None

    for line in sorted(lines, key=top_y):
        if top_y(line) <= top_y(name_line):
            continue
        if line["box"][0] < name_line["box"][2] and is_buyer_line(line["text"]):
            return None
        words = split_words(line["text"].lower())
        is_label = bool(words) and (words[0] == "address" or looks_like(words[0], "address"))
        line_height = line["box"][3] - line["box"][1]
        close_under_name = top_y(line) - top_y(name_line) <= 6 * line_height
        on_supplier_side = line["box"][0] < name_line["box"][2]
        if not (is_label and close_under_name and on_supplier_side):
            continue
        name_height = line_height
        if ":" in line["text"] and line["text"].split(":", 1)[1].strip():
            return normalize_address(line["text"].split(":", 1)[1].strip())
        right = lines_to_the_right(lines, line)
        if not right:
            return None
        first = right[0]
        address = first["text"]
        for other in lines:
            starts_same = abs(left_x(other) - left_x(first)) <= 15
            just_under = 0 < top_y(other) - top_y(first) <= 2 * name_height
            if starts_same and just_under:
                address += " " + other["text"]
                break
        return normalize_address(address)
    return None


def is_buyer_line(text):
    text = text.lower()
    for word in BUYER_WORDS:
        if word in text:
            return True
    return False


def find_vendor_line(lines):
    for line in sorted(lines, key=top_y):
        has_long_word = False
        for word in split_words(line["text"].lower()):
            if len(word) >= 4 and word.isalpha():
                has_long_word = True
        if line["score"] >= 0.9 and has_long_word and not is_heading(line["text"]) and not is_label_line(line["text"]):
            return line
    return None


def find_supplier_block(lines):
    for line in lines:
        text = line["text"].lower().strip()
        is_block_heading = starts_with_any(text, SUPPLIER_ADDRESS_LABELS) or (text.startswith("sup") and "address" in text)
        if not is_block_heading:
            continue
        width = line["box"][2] - line["box"][0]
        block = []
        for other in lines:
            below = other["box"][1] > line["box"][1]
            same_column = abs(left_x(other) - left_x(line)) <= width / 2 or starts_under(other, line)
            if below and same_column:
                block.append(other)
        block.sort(key=top_y)
        return block
    return []


def block_address(block):
    for line in block[:4]:
        words = split_words(line["text"].lower())
        if words and (words[0] == "address" or looks_like(words[0], "address")) and ":" in line["text"]:
            return line["text"].split(":", 1)[1].strip()
    return None


def block_address_lines(block):
    address = block_value(block, 1)
    if not address or len(block) < 3:
        return address
    next_text = block[2]["text"].strip()
    if next_text[:1].islower() and ":" not in next_text:
        address += " " + next_text
    return address


def block_value(block, position):
    if position >= len(block):
        return None
    text = block[position]["text"]
    if ":" in text:
        return text.split(":", 1)[1].strip()
    return text.strip()


def is_label_line(text):
    text = text.lower().strip()
    for labels in ALL_LABELS:
        for label in labels:
            next_character = text[len(label):len(label) + 1]
            if text.startswith(label) and (next_character == "" or not next_character.isalpha()) and has_digit(text):
                return True
    return False


def is_heading(text):
    text = text.lower()
    for word in NOT_A_NAME:
        if word in text:
            return True
    return False


def find_currency(lines):
    for line in lines:
        text = line["text"].lower()
        if "$" in text:
            return "USD"
        position = text.find("usd")
        if position >= 0 and not text[position + 3:position + 4].isdigit():
            return "USD"
    return "PKR"


# ---------- 5. Where is the value? ----------


def value_after_label(text, label):
    if not text.lower().startswith(label):
        return None
    value = text[len(label):].strip(" :#.")
    return value or None


def lines_to_the_right(lines, label_line):
    found = []
    for line in lines:
        if line is label_line:
            continue
        if line["box"][0] > middle_x(label_line) and same_row(label_line["box"], line["box"]):
            found.append(line)
    found.sort(key=left_x)
    return found


def value_to_the_right(lines, label_line):
    for line in lines_to_the_right(lines, label_line):
        if line["text"].strip(" :#"):
            return line["text"]
    return None


def value_far_right(lines, label_line):
    found = lines_to_the_right(lines, label_line)
    if not found:
        return None
    last = found[-1]
    further = lines_to_the_right(lines, last)
    while further:
        last = further[-1]
        further = lines_to_the_right(lines, last)
    return last["text"]


def value_below(lines, label_line):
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


def add_rest_from_next_line(lines, code):
    if not code or not is_fbr_invoice_number(code):
        return code
    for line in lines:
        if not line["text"].strip().upper().endswith(code.upper()):
            continue
        below = line_right_under(lines, line)
        if below is None:
            continue
        rest = below["text"].strip()
        if rest.isalnum() and has_digit(rest) and len(rest) <= 6:
            return code + rest.upper()
    return code


def line_right_under(lines, line):
    height = line["box"][3] - line["box"][1]
    for other in lines:
        same_start = abs(left_x(other) - left_x(line)) <= height / 2
        gap = top_y(other) - line["box"][3]
        if other is not line and same_start and 0 <= gap <= height / 2:
            return other
    return None


# ---------- 6. Clean a value, or say that it is not one ----------


def normalize_code(text):
    if not text or not has_digit(text):
        return None

    end = 0
    while end < len(text) and (is_letter(text[end]) or text[end] in " ."):
        end += 1
    if 0 < end < len(text) and text[end] in ":#":
        if count_letters(text[:end]) >= 3:
            return None
        text = text[end + 1:]

    text = cut_at(text, "|,")
    text = text.strip(" :#.：")
    text = drop_no_word(text)
    if starts_with_two_words(text):
        return None
    if not has_digit(text) or normalize_date(text):
        return None
    return text


def normalize_invoice_number(text):
    code = normalize_code(text)
    if code and is_fbr_invoice_number(code):
        return None
    if code and code.lower().startswith("date"):
        return None
    return code


def find_inv_word(lines):
    for line in lines:
        for word in line["text"].split():
            if word.lower().startswith("inv#") and has_digit(word):
                return word[4:]
    return None


def find_next_to_word_invoice(lines):
    for line in lines:
        if line["text"].strip().lower() != "invoice":
            continue
        value = value_to_the_right(lines, line)
        if value and len(value.split()) == 1:
            code = normalize_invoice_number(value)
            if code:
                return code
    return None


def is_fbr_invoice_number(code):
    code = code.strip().upper()
    digits = 0
    while digits < len(code) and code[digits].isdecimal():
        digits += 1
    if digits < 7 or digits > 13:
        return False
    rest = code[digits:]
    return len(rest) >= 8 and rest[0] == "D" and rest[1] in "I1" and rest.isalnum()


def find_number_next_to_no(lines):
    for label_line in lines:
        if label_line["text"].strip().lower() not in ("no:", "no.", "no"):
            continue
        label_box = label_line["box"]
        for line in sorted(lines, key=left_x):
            box = line["box"]
            on_right = box[0] > label_box[0] and box[0] - label_box[2] < 300
            rows_touch = box[1] < label_box[3] and box[3] > label_box[1]
            if line is not label_line and on_right and rows_touch:
                number = normalize_invoice_number(line["text"])
                if number:
                    return number
    return None


def find_fbr_number_anywhere(lines):
    for line in lines:
        for word in line["text"].replace(":", " ").replace("#", " ").split():
            if is_fbr_invoice_number(word):
                return word.upper()
    return None


def drop_no_word(text):
    if text[:2].lower() != "no":
        return text
    rest = text[2:]
    if rest.startswith(".") and rest[1:2].isspace():
        rest = rest[1:]
    if rest[:1].isspace():
        return rest.lstrip()
    return text


def starts_with_two_words(text):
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
    text = (text or "").strip(" :.-&")
    if count_letters(text) < 3 or is_heading(text) or starts_with_any(text.lower(), NEXT_LABEL_WORDS):
        return None
    if text[:1].isdigit():
        return None
    return text


def normalize_labelled_name(text):
    name = normalize_name(text)
    if name:
        return name
    text = (text or "").strip(" :.-&")
    lower = text.lower()
    if is_name_continuation(text) and "invoice" not in lower and "tax" not in lower \
            and not starts_with_any(lower, OWN_COMPANY_WORDS) \
            and not starts_with_any(lower, NEXT_LABEL_WORDS):
        return text
    return None


def normalize_po(text):
    code = normalize_code(text)
    if not code:
        return None
    words = code.replace("&", " & ").split()
    first = words[0]
    if first.lower().startswith("no."):
        first = first[3:]
    first = po_digits(first)
    if not first:
        return None
    po_numbers = [first]
    at = 1
    while at + 1 < len(words) and words[at] in ("&", "and") and po_digits(words[at + 1]):
        po_numbers.append(po_digits(words[at + 1]))
        at += 2
    return " ".join(po_numbers)


def po_digits(word):
    digits = ""
    for character in word:
        if not character.isdigit():
            break
        digits += character
    if len(digits) < 4 or digits.strip("0") == "":
        return None
    return digits


def drop_grn_no_word(text):
    text = text.strip(" :#.-=+±")
    if text.lower()[:2] in ("no", "n0"):
        text = text[2:].strip(" :#.-=+±")
    return text


def normalize_grn(text):
    if not text:
        return None
    text = drop_grn_no_word(text)
    number = ""
    for character in text:
        if not character.isdigit():
            break
        number += character
    number = number.lstrip("0")
    if len(number) < 4:
        return None
    return number


def normalize_ntn(text):
    code = normalize_code(text)
    if not code:
        return None
    code = code.split()[0].strip("()")
    if code.lower().startswith("no."):
        code = code[3:]
    if len(code) == 7 and code[0].isalpha() and code[1:].isdecimal():
        return code.upper()
    digits = only_digits(code)
    if len(digits) < 7 or len(digits) > 13 or is_buyer_number(code):
        return None
    return code


def normalize_strn(text):
    code = normalize_code(text)
    if not code:
        return None
    if code.lower().startswith("no."):
        code = code[3:]
    digits = only_digits(code)
    if code.upper().startswith("S-") and len(digits) == 8 and not is_buyer_number(code[2:]):
        return code.upper()
    if len(digits) < 11 or len(digits) > 13 or is_buyer_number(code):
        return None
    return code


def is_registration_number(text):
    for position in range(1, len(text) - 1):
        if text[position] == "-" and text[position - 1].isdecimal() and text[position + 1].isdecimal():
            return True
    return False


def is_buyer_number(code):
    for wrong, right in (("L", "1"), ("l", "1"), ("I", "1"), ("O", "0"), ("o", "0")):
        code = code.replace(wrong, right)
    digits = only_digits(code)
    for buyer in config.BUYER_TAX_NUMBERS:
        if digits.startswith(buyer) or buyer.startswith(digits):
            return True
    return False


def normalize_address(text):
    if not text or len(text) < 10 or is_heading(text):
        return None
    if starts_with_any(text.lower().strip(), NOT_AN_ADDRESS):
        return None
    return text.strip()


def normalize_date(text):
    if not text:
        return None
    text = text.strip().lstrip(":").strip()
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(text, date_format).strftime("%Y-%m-%d")
        except ValueError:
            continue
    words = text.split()
    if len(words) > 1:
        return normalize_date(words[0])
    return None


def normalize_amount(text):
    if not text:
        return None
    numbers = find_numbers(text)
    if not numbers:
        return None
    number = numbers[-1]
    if "," in number[:-3] and number[-3] == ",":
        number = number[:-3] + "." + number[-2:]
    return number.replace(",", "")


def normalize_percent(text):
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
    rate = normalize_percent(text)
    if rate is None or float(rate) > 30:
        return None
    return rate


# ---------- 7. Line items ----------

# Heading words of the line item table, one list per line column of the form (same idea as the header labels).
# Words that are found anywhere in the heading are in *_LABELS, whole words only are in *_WORDS.

# Line column: Value incl. Tax
LINE_VALUE_INCL_TAX_LABELS = ["incl", "including", "line total", "val inc", "value inc", "total in", "inc. tax",
                              "inc tax", "inc-s.t", "inc s.t", "incl-gst", "incl gst", "total price"]
# Line column: Sales Tax
LINE_SALES_TAX_LABELS = ["st amount", "tax amount", "gst payable", "g.s.t. payable", "g.s.t payable", "tax payable"]
# Line column: Value excl. Tax
LINE_VALUE_EXCL_TAX_LABELS = ["excl", "exclusive", "excluded", "exic", "exlc", "exel", "amount", "amt after"]
LINE_VALUE_EXCL_TAX_WORDS = ["ex", "exc"]
# Line column: Tax %
LINE_TAX_PERCENT_LABELS = ["rate of", "st rate", "tax rate", "tax%", "tax %", "gst %", "gst%", "^%"]
# Line column: Further Tax (not on the form)
LINE_FURTHER_TAX_LABELS = ["further", "other", "fur. tax", "fur tax", "f.tax", "f. tax"]
# Line column: Sales Tax, short words (checked after Tax % and Further Tax, because "tax" is in all of them)
LINE_SALES_TAX_SHORT_LABELS = ["sales tax", "sale tax", "gst", "g.st", "gs.t", "g.s.t", "tax"]
LINE_SALES_TAX_SHORT_WORDS = ["st", "s.t"]
# Line column: Discount (not on the form)
LINE_DISCOUNT_LABELS = ["disc"]
# Line column: Quantity
LINE_QUANTITY_LABELS = ["qty", "quantity", "quanity", "spld"]
# Line column: Rate
LINE_RATE_LABELS = ["rate", "price"]
# Line column: HS Code
LINE_HS_CODE_LABELS = ["hs", "h.s", "hscode"]
# Line column: UOM
LINE_UOM_LABELS = ["uom", "unit"]
# Units written in the rows, never a description
UNIT_WORDS = ["pcs", "pieces", "piece", "nos", "kg", "kgs", "ltr", "litre", "liter", "set", "sets", "each", "meter",
              "meters", "mtr", "roll", "rolls", "box", "pack", "pair", "dozen"]
# Line column: Description
LINE_DESCRIPTION_LABELS = ["desc", "item", "goods", "particular", "product", "details"]
# Last chances, when no list above matched
LINE_VALUE_INCL_TAX_LAST_LABELS = ["total value"]
LINE_VALUE_EXCL_TAX_LAST_LABELS = ["value"]
LINE_VALUE_INCL_TAX_TOTAL_LABELS = ["total"]
LINE_VALUE_INCL_TAX_TOTAL_WORDS = ["net"]

# The ORDER matters: the first rule that matches the heading wins.
# Format: (column key, labels found anywhere in the heading, whole words)
COLUMN_RULES = [
    ("amount_incl_tax", LINE_VALUE_INCL_TAX_LABELS, []),
    ("sales_tax", LINE_SALES_TAX_LABELS, []),
    ("amount", LINE_VALUE_EXCL_TAX_LABELS, LINE_VALUE_EXCL_TAX_WORDS),
    ("tax_rate", LINE_TAX_PERCENT_LABELS, []),
    ("further_tax", LINE_FURTHER_TAX_LABELS, []),
    ("sales_tax", LINE_SALES_TAX_SHORT_LABELS, LINE_SALES_TAX_SHORT_WORDS),
    ("discount", LINE_DISCOUNT_LABELS, []),
    ("quantity", LINE_QUANTITY_LABELS, []),
    ("rate", LINE_RATE_LABELS, []),
    ("hs_code", LINE_HS_CODE_LABELS, []),
    ("uom", LINE_UOM_LABELS, []),
    ("description", LINE_DESCRIPTION_LABELS, []),
    ("amount_incl_tax", LINE_VALUE_INCL_TAX_LAST_LABELS, []),
    ("amount", LINE_VALUE_EXCL_TAX_LAST_LABELS, []),
    ("amount_incl_tax", LINE_VALUE_INCL_TAX_TOTAL_LABELS, LINE_VALUE_INCL_TAX_TOTAL_WORDS),
]
NUMBER_COLUMNS = ("quantity", "rate", "amount", "tax_rate", "sales_tax", "further_tax", "discount", "amount_incl_tax")

# Line column: Quantity (misspellings of the heading)
QUANTITY_WORDS = ["qty", "qnty", "quantity", "quanity"]


def is_quantity_word(word):
    return word in QUANTITY_WORDS or looks_like(word, "quantity")


def has_quantity_word_in(text):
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
    items = read_table_items(lines)
    if not items:
        items = single_item_from_total_row(lines)
    return items


def single_item_from_total_row(lines):
    found = find_total_row(lines)
    if not found:
        return []
    total_line, amount, sales_tax, amount_incl_tax = found

    matches = []
    for line in lines:
        if top_y(line) >= top_y(total_line) - 5:
            continue
        if has_letter(line["text"]):
            continue
        value = to_number(normalize_amount(line["text"]))
        if value and abs(value - to_number(amount_incl_tax)) <= 1:
            matches.append(line)
    if len(matches) != 1:
        return []
    item_line = matches[0]
    row = [line for line in lines if abs(middle_y(line) - middle_y(item_line)) <= 8]

    texts = []
    for line in lines:
        near = top_y(item_line) - 14 <= top_y(line) <= top_y(item_line) + 4
        if near and has_letter(line["text"]) and not is_quantity_text(line["text"]) \
                and not is_hs_code_line(line["text"]) and line["box"][0] < item_line["box"][0]:
            texts.append(line)
    texts.sort(key=lambda line: (line["box"][0] // 40, top_y(line)))
    description = ""
    if texts:
        first = texts[0]
        description = first["text"]
        for line in lines:
            under = 0 < top_y(line) - top_y(first) <= 14 and abs(line["box"][0] - first["box"][0]) <= 8
            if under and line["score"] >= 0.9 and has_letter(line["text"]) and not is_hs_code_line(line["text"]):
                description += " " + line["text"]
                break

    quantity = ""
    for line in row:
        if is_quantity_text(line["text"]):
            quantity = normalize_amount(line["text"].split(":")[-1]) or ""
            if not is_positive(quantity):
                quantity = ""

    rate = to_number(sales_tax) / to_number(amount) * 100
    tax_rate = str(round(rate)) if abs(rate - round(rate)) <= 0.1 else ""

    item = {key: "" for key in LINE_FIELDS}
    item.update({"description": description, "quantity": quantity, "amount": amount, "tax_rate": tax_rate,
                 "sales_tax": sales_tax, "amount_incl_tax": amount_incl_tax})
    return [item]


def is_hs_code_line(text):
    words = split_words(text.lower())
    if not words or words[0] != "hs":
        return False
    return ":" in text or (len(words) > 1 and words[1] == "code")


def is_quantity_text(text):
    words = split_words(text.lower())
    return bool(words) and ":" in text and (words[0] == "qty" or looks_like(words[0], "qty"))


def read_table_items(lines):
    rows, columns = find_table(lines)
    if not rows:
        return []

    items = []
    waiting = None
    for row in rows:
        if is_total_row(row):
            break
        item = read_row(row, columns)
        if items and not is_positive(item.get("quantity")) and is_column_total_row(items, row):
            break
        if not item or is_empty_table_row(item):
            continue
        if waiting:
            join_with_item_above(waiting, item)
            item = waiting
            waiting = None
        if items and is_rest_of_item_above(items[-1], item):
            join_with_item_above(items[-1], item)
            continue
        if items and is_sum_of_items(items, item):
            break

        has_quantity_or_amount = is_positive(item.get("quantity")) or is_positive(item.get("amount"))
        has_money = is_positive(item.get("amount")) or is_positive(item.get("amount_incl_tax"))
        if items and not has_quantity_or_amount:
            join_with_item_above(items[-1], item)
        elif not items and not has_quantity_or_amount and item.get("description"):
            waiting = item
        elif has_money or (has_quantity_or_amount and item.get("description")):
            items.append(item)

    result = []
    for item in items:
        fix_item(item)
        row = {}
        for key in LINE_FIELDS:
            row[key] = item.get(key, "")
        result.append(row)
    return result


def is_column_total_row(items, row):
    numbers = []
    for line in row:
        number = to_number(normalize_amount(line["text"]))
        if number:
            numbers.append(number)
    for name in ("amount", "sales_tax", "amount_incl_tax"):
        total = 0
        for item in items:
            total += to_number(item.get(name)) or 0
        for number in numbers:
            if total and abs(number - total) <= 1:
                return True
    return False


def is_rest_of_item_above(above, item):
    if not is_positive(item.get("rate")) and not item.get("hs_code") and is_positive(item.get("amount")) \
            and item.get("amount") == above.get("amount"):
        return True
    if is_positive(above.get("quantity")) and is_positive(above.get("amount")):
        return False
    for name in NUMBER_COLUMNS:
        if item.get(name) and above.get(name):
            return False
    return True


def is_sum_of_items(items, item):
    if is_positive(item.get("rate")) or item.get("hs_code"):
        return False
    amount = to_number(item.get("amount"))
    if not amount:
        return False
    total = 0
    total_quantity = 0
    for above in items:
        total += to_number(above.get("amount")) or 0
        total_quantity += to_number(above.get("quantity")) or 0
    quantity = to_number(item.get("quantity"))
    if quantity and abs(quantity - total_quantity) > 0.01:
        return False
    return abs(total - amount) <= 1


def extract_totals_row(lines):
    rows, columns = find_table(lines)
    if not rows:
        return {}
    for index, row in enumerate(rows):
        if is_total_row(row):
            totals = read_row(row, columns)
            totals.pop("description", None)
            has_money = totals.get("amount") or totals.get("sales_tax") or totals.get("amount_incl_tax")
            if not has_money and index > 0 and not has_letter(row_text(rows[index - 1])):
                above = read_row(rows[index - 1], columns)
                for name, value in above.items():
                    if not totals.get(name):
                        totals[name] = value
            fix_item(totals)
            return totals
    return {}


def find_table(lines):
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
    heights = []
    for line in lines:
        heights.append(line["box"][3] - line["box"][1])
    heights.sort()
    if not heights:
        heights = [20]
    gap = heights[len(heights) // 2] * 0.6

    numbers = []
    for line in lines:
        if has_digit(line["text"]) and not has_letter(line["text"]):
            numbers.append(line)
    best_tilt = 0
    best_numbers = len(rows_at_tilt(numbers, 0, gap))
    best_all = len(rows_at_tilt(lines, 0, gap))
    for tilt in TILTS:
        number_rows = len(rows_at_tilt(numbers, tilt, gap))
        all_rows = len(rows_at_tilt(lines, tilt, gap))
        if number_rows < best_numbers or (number_rows == best_numbers and all_rows < best_all):
            best_tilt = tilt
            best_numbers = number_rows
            best_all = all_rows
    return rows_at_tilt(lines, best_tilt, gap)


TILTS = [0.005, -0.005, 0.01, -0.01, 0.015, -0.015, 0.02, -0.02, 0.025, -0.025, 0.03, -0.03, 0.035, -0.035,
         0.04, -0.04]


def rows_at_tilt(lines, tilt, gap):
    rows = []
    for line in sorted(lines, key=lambda line: straight_y(line, tilt)):
        if rows and abs(straight_y(line, tilt) - straight_y(rows[-1][0], tilt)) < gap:
            rows[-1].append(line)
        else:
            rows.append([line])
    for row in rows:
        row.sort(key=middle_x)
    return rows


def straight_y(line, tilt):
    return middle_y(line) - tilt * middle_x(line)


def row_text(row):
    texts = []
    for line in row:
        texts.append(line["text"])
    return " ".join(texts).lower()


def is_total_row(row):
    text = row_text(row)
    if has_word(text, "total", whole=False) or has_word(text, "subtotal", whole=False):
        return True
    for word in split_words(text):
        if looks_like(word, "total"):
            return True
    return False


def find_header(rows):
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
            while last + 1 < len(rows) and last - index < 2 and is_word_row(rows[last + 1]):
                last += 1
            return first, last

    for index, row in enumerate(rows):
        names = []
        for line in row:
            name = column_name(line["text"])
            if name and name not in names:
                names.append(name)
        if len(names) >= 3 and is_word_row(row):
            last = index
            if last + 1 < len(rows) and is_word_row(rows[last + 1]):
                last += 1
            return index, last
    return None


def is_word_row(row):
    stray_numbers = 0
    has_rate = False
    for line in row:
        text = line["text"].strip()
        if not has_digit(text):
            continue
        if "%" in text and len(text) <= 8:
            has_rate = True
            continue
        if not (text.isdecimal() and len(text) <= 6):
            return False
        stray_numbers += 1
    if has_rate and not only_heading_words(row) and count_heading_words(row) < 2:
        return False
    return stray_numbers * 2 < len(row)


def count_heading_words(row):
    count = 0
    for line in row:
        if has_letter(line["text"]) and column_name(line["text"]):
            count += 1
    return count


def only_heading_words(row):
    for line in row:
        if has_letter(line["text"]) and not column_name(line["text"]):
            return False
    return True


def build_columns(header_rows):
    columns = []
    for row in header_rows:
        for line in row:
            x = middle_x(line)
            column = column_at(columns, x) or column_right_above(columns, line)
            if column:
                column["label"] += " " + line["text"]
                column["left"] = min(column["left"], line["box"][0])
                column["right"] = max(column["right"], line["box"][2])
            else:
                columns.append({"label": line["text"], "left": line["box"][0], "right": line["box"][2], "x": x})

    for column in columns:
        column["name"] = column_name(column["label"])

    for column in columns:
        if column["name"] is None and has_word(column["label"].lower(), "pcs"):
            column["name"] = "quantity"

    for column in columns:
        if column["name"]:
            return columns
    return []


def column_at(columns, x):
    for column in columns:
        if column["left"] <= x <= column["right"]:
            return column
    return None


def column_right_above(columns, line):
    width = line["box"][2] - line["box"][0]
    for column in columns:
        overlap = min(line["box"][2], column["right"]) - max(line["box"][0], column["left"])
        narrower = min(width, column["right"] - column["left"])
        if overlap > narrower / 2:
            return column
    return None


def column_name(label):
    label = " ".join(label.lower().split())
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
        return "quantity"
    return None


def read_row(row, columns):
    item = {}
    for line in row:
        text = line["text"].strip()
        if is_serial_heading(text):
            continue
        if has_letter(text):
            name = nearest_column(known_columns(columns), line)["name"]
            if name in NUMBER_COLUMNS and is_words_text(text) and text_columns(columns):
                name = nearest_column(text_columns(columns), line)["name"]
        else:
            name = nearest_column(columns, line)["name"]
        if is_hs_code_line(text):
            name = "description"
        if name is None:
            continue

        rate = normalize_rate(text)
        if rate and to_number(rate) and not has_letter(text) and not item.get("tax_rate"):
            item["tax_rate"] = rate
            continue

        if name in NUMBER_COLUMNS:
            value = normalize_amount(text) or ""
            if name == "quantity" and not item.get("uom"):
                unit = unit_after_number(text)
                if unit:
                    item["uom"] = unit
        else:
            value = text
        if not value:
            continue
        if name == "description" and value.isdecimal() and len(value) <= 3:
            continue
        if name == "description":
            item[name] = (item.get(name, "") + " " + value).strip()
        elif name in ("rate", "tax_rate") and item.get(name):
            continue
        elif name == "tax_rate" and not to_number(normalize_rate(value)):
            continue
        elif name == "amount" and is_quantity_times_rate(item):
            continue
        else:
            item[name] = value
    return item


def is_quantity_times_rate(item):
    quantity = to_number(item.get("quantity"))
    rate = to_number(item.get("rate"))
    amount = to_number(item.get("amount"))
    if not quantity or not rate or not amount:
        return False
    return abs(quantity * rate - amount) <= 1


# Line column: # (the serial number column, it is dropped)
SERIAL_HEADINGS = ["s.", "s", "no.", "no", "sr.", "sr", "sr.#", "sr#", "s#", "#", "s.no", "s.no.", "s/no", "sno"]


def is_serial_heading(text):
    return text.lower().replace(" ", "") in SERIAL_HEADINGS


def unit_after_number(text):
    words = text.split()
    if len(words) == 1:
        start = 0
        while start < len(text) and not is_letter(text[start]):
            start += 1
        words = [text[:start], text[start:]]
    if len(words) != 2 or not has_digit(words[0]):
        return None
    unit = words[1].strip(".,")
    if unit.isalpha() and len(unit) <= 6:
        return unit
    return None


def is_words_text(text):
    if count_letters(text) < 4 or unit_after_number(text) or column_name(text):
        return False
    return text.lower().strip(" .") not in UNIT_WORDS


def text_columns(columns):
    found = []
    for column in known_columns(columns):
        if column["name"] not in NUMBER_COLUMNS:
            found.append(column)
    return found


def known_columns(columns):
    known = []
    for column in columns:
        if column["name"]:
            known.append(column)
    return known


def nearest_column(columns, line):
    best = columns[0]
    for column in columns:
        if abs(column["x"] - middle_x(line)) < abs(best["x"] - middle_x(line)):
            best = column
    return best


def is_empty_table_row(item):
    for name, value in item.items():
        if name in NUMBER_COLUMNS:
            if is_positive(value):
                return False
        elif value.strip(" .0123456789\t\n\r\f\v"):
            return False
    return True


def join_with_item_above(above, item):
    for name, value in item.items():
        if name in ("description", "hs_code", "uom"):
            above[name] = (above.get(name, "") + " " + value).strip()
        elif not above.get(name):
            above[name] = value


def fix_item(item):
    code, rest = split_hs_code(item.get("hs_code", ""))
    if code:
        item["hs_code"] = code
        item["description"] = (rest + " " + item.get("description", "")).strip()

    if has_letter(item.get("hs_code", "")):
        item["description"] = (item["hs_code"] + " " + item.get("description", "")).strip()
        item["hs_code"] = ""

    code, rest = take_hs_code_out(item.get("description", ""))
    if code and not item.get("hs_code"):
        item["hs_code"] = code
        item["description"] = rest

    item["description"] = drop_serial_number(item.get("description", ""))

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

    if amount and total and total < amount:
        if not item.get("sales_tax"):
            item["sales_tax"] = item["amount_incl_tax"]
        item["amount_incl_tax"] = ""
        total = None

    if not item.get("sales_tax") and amount and total and total > amount:
        item["sales_tax"] = f"{total - amount:.2f}"

    sales_tax = to_number(item.get("sales_tax"))
    if not item.get("tax_rate") and amount and sales_tax:
        item["tax_rate"] = whole_percent(sales_tax, amount)


def whole_percent(part, whole):
    percent = part / whole * 100
    if abs(percent - round(percent)) <= 0.05 and 0 < round(percent) <= 30:
        return str(round(percent))
    return ""


def move_total_column_to_amount(items, fields):
    subtotal = to_number(fields.get("subtotal"))
    if not items or not subtotal:
        return
    total = 0
    for item in items:
        if item.get("amount") or item.get("sales_tax") or not item.get("amount_incl_tax"):
            return
        total += to_number(item["amount_incl_tax"])
    if abs(total - subtotal) > len(items):
        return
    for item in items:
        item["amount"] = item["amount_incl_tax"]
        item["amount_incl_tax"] = ""


def fill_tax_from_header(items, fields):
    rate = to_number(fields.get("sales_tax_rate"))
    bill_tax = to_number(fields.get("tax"))
    if not items or not rate or not bill_tax:
        return
    taxes = []
    for item in items:
        amount = to_number(item.get("amount"))
        if not amount or item.get("sales_tax") or item.get("amount_incl_tax"):
            return
        taxes.append(round(amount * rate / 100, 2))
    if abs(sum(taxes) - bill_tax) > len(items):
        return
    for item, tax in zip(items, taxes):
        item["tax_rate"] = fields["sales_tax_rate"]
        item["sales_tax"] = f"{tax:.2f}"
        item["amount_incl_tax"] = f"{to_number(item['amount']) + tax:.2f}"


def fill_grn_from_page(items, lines):
    grn = find_grn_number(lines)
    if not grn:
        return
    for item in items:
        if not item.get("grn_number"):
            item["grn_number"] = grn


def fill_total_quantity_from_items(fields, items):
    if fields.get("total_quantity") or not items:
        return
    total = 0
    for item in items:
        quantity = to_number(item.get("quantity"))
        if not quantity:
            return
        total += quantity
    fields["total_quantity"] = f"{total:g}"


def split_hs_code(text):
    if len(text) < 7 or not text[:4].isdecimal() or text[4] != ".":
        return "", ""
    end = 5
    while end < len(text) and end < 9 and text[end].isdecimal():
        end += 1
    rest = text[end:].lstrip()
    if end < 7 or not has_letter(rest):
        return "", ""
    return text[:end], rest


# Line column: HS Code (words that may sit in front of the code)
HS_CODE_WORDS = ["hs code", "h.s code", "h.s. code", "hsc", "h.s.", "h.s", "hs"]


def take_hs_code_out(text):
    lower = text.lower()
    for word in HS_CODE_WORDS:
        start = lower.find(word)
        if start == -1 or (start > 0 and is_word_character(lower[start - 1])):
            continue
        after = start + len(word)
        if after < len(lower) and is_letter(lower[after]):
            continue
        numbers = find_numbers(text[after:after + 20])
        if not numbers:
            continue
        found = numbers[0]
        code = found
        if len(code) >= 7 and code[4] == ",":
            code = code[:4] + "." + code[5:]
        if len(code) < 7 or not code[:4].isdecimal() or code[4] != ".":
            continue
        end = text.find(found, after) + len(found)
        if start > 0 and text[start - 1] == "(":
            start -= 1
        if end < len(text) and text[end] == ")":
            end += 1
        rest = (text[:start] + " " + text[end:]).split()
        return code, " ".join(rest)
    return "", text


def drop_serial_number(text):
    end = 0
    while end < len(text) and text[end].isdecimal():
        end += 1
    after = end
    while after < len(text) and text[after].isspace():
        after += 1
    if 1 <= end <= 3 and end < after < len(text) and is_letter(text[after]):
        return text[after:]
    return text


# ---------- 8. Small text helpers ----------


def left_x(line):
    return line["box"][0]


def top_y(line):
    return line["box"][1]


def starts_under(line, heading):
    return line["box"][0] < heading["box"][0] < line["box"][2]


def middle_x(line):
    return (line["box"][0] + line["box"][2]) / 2


def middle_y(line):
    return (line["box"][1] + line["box"][3]) / 2


def same_row(box_a, box_b):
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
    return character.isascii() and character.isalpha()


def has_letter(text):
    for character in text:
        if is_letter(character):
            return True
    return False


def text_after_word(text, label):
    at = text.lower().find(label)
    if at == -1:
        return None
    if at > 0 and is_letter(text[at - 1]):
        return None
    return text[at + len(label):]


def looks_like(word, target):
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
    for beginning in beginnings:
        if text.startswith(beginning):
            return True
    return False


def is_word_character(character):
    return character.isalnum() or character == "_"


def split_words(text):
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
    digits = ""
    for character in text:
        if character.isdecimal():
            digits += character
    return digits


def find_numbers(text):
    numbers = []
    position = 0
    while position < len(text):
        if text[position].isdecimal():
            end = read_number(text, position)
            number = text[position:end]
            dots = number.count(".")
            if dots > 1:
                number = number.replace(".", ",", dots - 1)
            numbers.append(number)
            position = end
        else:
            position += 1
    return numbers


def read_number(text, start, commas=True):
    end = start
    while end < len(text) and (text[end].isdecimal() or (commas and text[end] == ",")):
        end += 1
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
    for position in range(len(text)):
        if text[position] in signs:
            return text[:position]
    return text


def to_number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def is_positive(text):
    number = to_number(text)
    return number is not None and number > 0
