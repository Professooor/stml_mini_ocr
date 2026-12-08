import threading
from pathlib import Path

from app.errors import ServiceError
from app.services import invoice_extraction_service as extraction
from app.services import invoice_data_service, ocr_service

file_lock = threading.Lock()

# ---------- 1. Form field, its label list and the check of its value ----------

FIELD_LABELS = {
    "vendor_name": ("SUPPLIER_NAME_LABELS", extraction.normalize_labelled_name),
    "supplier_ntn": ("SUPPLIER_NTN_LABELS", extraction.normalize_ntn),
    "supplier_strn": ("SUPPLIER_STRN_LABELS", extraction.normalize_strn),
    "invoice_number": ("INVOICE_NUMBER_LABELS", extraction.normalize_invoice_number),
    "invoice_date": ("INVOICE_DATE_LABELS", extraction.normalize_date),
    "fbr_invoice_number": ("FBR_INVOICE_NUMBER_LABELS", extraction.normalize_code),
    "po_number": ("PO_NUMBER_LABELS", extraction.normalize_po),
    "subtotal": ("VALUE_EXCL_TAX_LABELS", extraction.normalize_amount),
    "tax": ("SALES_TAX_LABELS", extraction.normalize_amount),
    "total_due": ("TOTAL_INCL_TAX_LABELS", extraction.normalize_amount),
    "sales_tax_rate": ("SALES_TAX_PERCENT_LABELS", extraction.normalize_rate),
    "discount": ("DISCOUNT_LABELS", extraction.normalize_amount),
    "further_tax": ("FURTHER_TAX_LABELS", extraction.normalize_amount),
    "total_quantity": ("TOTAL_QUANTITY_LABELS", extraction.normalize_amount),
}


def list_name_of(field):
    return FIELD_LABELS[field][0]


def check_of(field):
    return FIELD_LABELS[field][1]


def label_list_of(field):
    return getattr(extraction, list_name_of(field))


# ---------- 2. Is this a good, new label? ----------


def clean_label(text):
    if not text:
        return None
    label = " ".join(text.lower().strip(" :#.-").split())
    if len(label) < 2 or len(label) > 30:
        return None
    if not extraction.has_letter(label) or extraction.has_digit(label):
        return None
    for character in ['"', "\\", "[", "]"]:
        if character in label:
            return None
    return label


def is_known_label(label, label_list):
    for known in label_list:
        if label.startswith(known):
            return True
    return False


def is_new_label(label):
    for field in FIELD_LABELS:
        if is_known_label(label, label_list_of(field)):
            return False
    one_word = len(label.split()) == 1
    if one_word and extraction.column_name(label):
        return False
    return True


def has_label_inside(label, known):
    if len(known) < 3:
        return False
    position = label.find(known)
    return position > 0 and label[position - 1] == " "


# ---------- 3. Add a label to its list in invoice_extraction_service.py ----------


def code_file():
    return Path(extraction.__file__)


def add_label(field, label):
    if field not in FIELD_LABELS:
        raise ServiceError("Labels can not be added for this field.", 400, "UNKNOWN_LABEL_FIELD")
    label = clean_label(label)
    if label is None:
        raise ServiceError("A label must be 2 to 30 letters, with no digits.", 400, "INVALID_LABEL")

    with file_lock:
        label_list = label_list_of(field)
        if label not in label_list:
            write_label_in_code(list_name_of(field), label)
            label_list.append(label)
    return {"field": field, "label": label}


def write_label_in_code(list_name, label):
    with open(code_file(), encoding="utf-8", newline="") as file:
        code = file.read()

    start = code.find("\n" + list_name + " = [")
    if start < 0:
        raise ServiceError(list_name + " was not found in the code.", 500, "LABEL_LIST_NOT_FOUND")
    end = code.find("]", start)

    newline = "\n"
    if "\r\n" in code:
        newline = "\r\n"
    spaces = " " * (len(list_name) + 4)
    code = code[:end] + "," + newline + spaces + '"' + label + '"' + code[end:]

    with open(code_file(), "w", encoding="utf-8", newline="") as file:
        file.write(code)


# ---------- 4. Learn a label from a value the user corrected ----------


def suggest_labels(document_id, page_number):
    invoice = invoice_data_service.get_invoice(document_id, page_number)
    lines = ocr_service.get_page_result(document_id, page_number)["lines"]
    suggestions = []
    for field in FIELD_LABELS:
        value = invoice["values"].get(field)
        if not value or value == invoice["extracted"].get(field):
            continue
        if extraction.to_number(value) == 0:
            continue
        label = find_label_of_value(lines, value, check_of(field))
        if label and is_new_label(label):
            suggestions.append({"field": field, "label": label, "value": value})
    return suggestions


def find_label_of_value(lines, value, check):
    for line in lines:
        label = text_before_value(line["text"], value, check)
        if label is None:
            continue
        if label == "":
            label = text_on_the_left(lines, line)
        label = clean_label(label)
        if label:
            return label
    return None


def text_before_value(text, value, check):
    words = text.replace(":", ": ").replace("#", "# ").split()
    for start in range(len(words)):
        piece = " ".join(words[start:])
        if piece.strip(" :#.").lower() == value.lower():
            return " ".join(words[:start])
        if same_value(check(piece), value):
            return " ".join(words[:start])
    return None


def same_value(found, value):
    if not found:
        return False
    if found == value:
        return True
    found_number = extraction.to_number(found)
    if found_number is None:
        return False
    return found_number == extraction.to_number(value)


def text_on_the_left(lines, value_line):
    best = None
    for other in lines:
        if other is value_line:
            continue
        if other["box"][2] > value_line["box"][0]:
            continue
        same_row = abs(extraction.middle_y(other) - extraction.middle_y(value_line)) <= 12
        if not same_row:
            continue
        if best is None or other["box"][2] > best["box"][2]:
            best = other
    if best is None:
        return ""
    return best["text"]


# ---------- 5. Learn the labels of a new bill (after OCR, before extraction) ----------


def learn_labels(lines):
    added = []
    for line in lines:
        if ":" not in line["text"]:
            continue
        label, value = line["text"].split(":", 1)
        label = clean_label(label)
        value = value.strip()
        if not value:
            value = extraction.value_to_the_right(lines, line)
        if not label or not value:
            continue
        field = field_of_new_label(label)
        if field and value_is_good(field, value):
            added.append(add_label(field, label))
    return added


def field_of_new_label(label):
    if not is_new_label(label):
        return None

    fields = []
    for field in FIELD_LABELS:
        for known in label_list_of(field):
            if has_label_inside(label, known) and field not in fields:
                fields.append(field)
    if len(fields) != 1:
        return None

    if fields[0] == "invoice_date":
        for word in extraction.split_words(label):
            if word in extraction.NOT_INVOICE_DATE_WORDS:
                return None
    return fields[0]


def value_is_good(field, value):
    if field in ("invoice_number", "po_number") and extraction.normalize_date(value):
        return False
    check = check_of(field)
    return bool(check(value))
