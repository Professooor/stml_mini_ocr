import threading

from app import config
from app.services import invoice_extraction_service as extraction
from app.services import storage_service

file_lock = threading.Lock()


# ---------- 1. Fields a supplier can have its own labels for: field -> (check of its value, its normal labels) ----------

FIELDS = {
    "supplier_ntn": (extraction.normalize_ntn, extraction.SUPPLIER_NTN_LABELS),
    "supplier_strn": (extraction.normalize_strn, extraction.SUPPLIER_STRN_LABELS),
    "invoice_number": (extraction.normalize_invoice_number, extraction.INVOICE_NUMBER_LABELS),
    "invoice_date": (extraction.normalize_date, extraction.INVOICE_DATE_LABELS),
    "fbr_invoice_number": (extraction.normalize_code, extraction.FBR_INVOICE_NUMBER_LABELS),
    "po_number": (extraction.normalize_po, extraction.PO_NUMBER_LABELS),
    "subtotal": (extraction.normalize_amount, extraction.VALUE_EXCL_TAX_LABELS),
    "tax": (extraction.normalize_amount, extraction.SALES_TAX_LABELS),
    "total_due": (extraction.normalize_amount, extraction.TOTAL_INCL_TAX_LABELS),
    "grn_number": (extraction.normalize_grn, extraction.GRN_NUMBER_LABELS),
}

AMOUNT_FIELDS = ["subtotal", "tax", "total_due"]

CURRENCY_WORDS = ["rs", "rs.", "rs:", "pkr"]


def check_of(field):
    return FIELDS[field][0]


def normal_labels_of(field):
    return FIELDS[field][1]


# ---------- 2. Read and write storage/supplier_labels.json ----------


def labels_file():
    return config.STORAGE_DIR / "supplier_labels.json"


def read_suppliers():
    if not labels_file().exists():
        return []
    return storage_service.read_json(labels_file())


def write_suppliers(suppliers):
    storage_service.write_json(labels_file(), suppliers)


# ---------- 3. Which supplier sent this bill? ----------


def find_supplier(suppliers, lines, vendor_name):
    page_numbers = numbers_on_page(lines)
    for supplier in suppliers:
        for number in supplier["numbers"]:
            if number in page_numbers:
                return supplier

    name = simple_name(vendor_name)
    for supplier in suppliers:
        if name and simple_name(supplier["name"]) == name:
            return supplier
    return None


def numbers_on_page(lines):
    numbers = []
    for line in lines:
        for word in line["text"].split():
            numbers.append(extraction.only_digits(word))
    return numbers


def simple_name(name):
    letters = ""
    for character in (name or "").lower():
        if character.isalnum():
            letters += character
    return letters


# ---------- 4. Read a bill with its supplier's own labels ----------


def apply_supplier_labels(fields, items, lines):
    supplier = find_supplier(read_suppliers(), lines, fields.get("vendor_name"))
    if supplier is None:
        return
    if supplier["name"]:
        fields["vendor_name"] = supplier["name"]

    for field in supplier["labels"]:
        value = extraction.find_anywhere(lines, supplier["labels"][field], check_of(field))
        if not value:
            continue
        if field == "grn_number":
            for item in items:
                item["grn_number"] = value
        else:
            fields[field] = value


# ---------- 5. Learn a supplier's labels from an invoice the user saved ----------


def learn_from_invoice(invoice, lines):
    with file_lock:
        suppliers = read_suppliers()
        supplier = find_supplier(suppliers, lines, invoice["values"].get("vendor_name"))
        is_new = supplier is None
        if is_new:
            supplier = {"name": "", "numbers": [], "labels": {}}

        learn_name(supplier, invoice)
        learn_numbers(supplier, invoice)
        for field in FIELDS:
            if field in AMOUNT_FIELDS and not amounts_look_right(invoice["values"]):
                continue
            saved = value_of(invoice["values"], invoice.get("line_items", []), field)
            read = value_of(invoice["extracted"], invoice.get("extracted_line_items", []), field)
            learn_label(supplier, field, saved, read, lines)

        if is_new and (supplier["name"] or supplier["numbers"]):
            suppliers.append(supplier)
        write_suppliers(suppliers)


def learn_name(supplier, invoice):
    name = (invoice["values"].get("vendor_name") or "").strip()
    if not name or name == invoice["extracted"].get("vendor_name"):
        return
    if extraction.normalize_name(name) and not is_part_of_label(name):
        supplier["name"] = name


def is_part_of_label(name):
    name = name.lower()
    for label in extraction.SUPPLIER_NAME_LABELS + extraction.SUPPLIER_ADDRESS_LABELS:
        if name in label:
            return True
    return False


def learn_numbers(supplier, invoice):
    for field in ("supplier_ntn", "supplier_strn"):
        number = invoice["values"].get(field) or ""
        digits = extraction.only_digits(number)
        if len(digits) < 7 or extraction.is_buyer_number(number):
            continue
        if digits not in supplier["numbers"]:
            supplier["numbers"].append(digits)


def amounts_look_right(values):
    if not extraction.to_number(values.get("tax")):
        return False
    return extraction.amounts_add_up(values)


def value_of(values, items, field):
    if field != "grn_number":
        return values.get(field)
    for item in items:
        if item.get("grn_number"):
            return item["grn_number"]
    return None


def learn_label(supplier, field, saved, read, lines):
    if not saved or same_value(saved, read):
        return
    check = check_of(field)
    labels = supplier["labels"].get(field, [])
    if same_value(extraction.find_anywhere(lines, labels, check), saved):
        return

    label = find_label_of_value(lines, saved, check)
    if label is None or is_label_of_other_field(field, label):
        return
    if not same_value(extraction.find_anywhere(lines, [label], check), saved):
        return

    new_labels = [label]
    for old in labels:
        if old != label:
            new_labels.append(old)
    supplier["labels"][field] = new_labels


def is_label_of_other_field(field, label):
    for other in FIELDS:
        if other == field:
            continue
        for known in normal_labels_of(other):
            if known.strip(" #:.") == label.strip(" #:."):
                return True
    return False


def same_value(found, value):
    if not found or not value:
        return False
    if str(found).strip().upper() == str(value).strip().upper():
        return True
    found_number = extraction.to_number(found)
    return found_number is not None and found_number == extraction.to_number(value)


# ---------- 6. Find the label printed before (or above) a value ----------


def find_label_of_value(lines, value, check):
    for line in lines:
        words = line["text"].split()
        for start in range(len(words) - 1, -1, -1):
            piece = " ".join(words[start:])
            if not same_value(check(piece), value):
                continue
            label = label_from_words(words[:start])
            if not label:
                label = label_from_line(line_on_the_left(lines, line))
            if not label:
                label = label_from_line(line_above(lines, line))
            if label:
                return label
            break
    return None


def label_from_line(line):
    if line is None:
        return None
    return label_from_words(line["text"].split())


def label_from_words(words):
    label_words = []
    for word in reversed(words):
        if extraction.has_digit(word) or len(label_words) == 4:
            break
        label_words.insert(0, word)
    while label_words and label_words[-1].lower() in CURRENCY_WORDS:
        label_words.pop()
    label = " ".join(label_words).lower().strip(" :")
    if not extraction.has_letter(label) or len(label) > 40:
        return None
    return label


def line_on_the_left(lines, value_line):
    best = None
    for other in lines:
        if other is value_line or other["box"][2] > value_line["box"][0]:
            continue
        if not extraction.same_row(other["box"], value_line["box"]):
            continue
        if best is None or other["box"][2] > best["box"][2]:
            best = other
    return best


def line_above(lines, value_line):
    height = value_line["box"][3] - value_line["box"][1]
    best = None
    for other in lines:
        box = other["box"]
        overlaps = box[0] < value_line["box"][2] and box[2] > value_line["box"][0]
        gap = value_line["box"][1] - box[3]
        if other is value_line or not overlaps or gap < -height / 2 or gap > 2 * height:
            continue
        if best is None or box[3] > best["box"][3]:
            best = other
    return best
