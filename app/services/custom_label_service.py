import threading

from app import config
from app.errors import ServiceError
from app.services import invoice_extraction_service as extraction
from app.services import invoice_data_service, ocr_service, storage_service

file_lock = threading.Lock()

# ---------- 1. Which label list belongs to which form field ----------

# (list name, label list, a function that reads a value written in another way, or None)
FIELD_LABELS = {
    "supplier_ntn": ("SUPPLIER_NTN_LABELS", extraction.SUPPLIER_NTN_LABELS, None),
    "supplier_strn": ("SUPPLIER_STRN_LABELS", extraction.SUPPLIER_STRN_LABELS, None),
    "invoice_number": ("INVOICE_NUMBER_LABELS", extraction.INVOICE_NUMBER_LABELS, None),
    "invoice_date": ("INVOICE_DATE_LABELS", extraction.INVOICE_DATE_LABELS, extraction.normalize_date),
    "fbr_invoice_number": ("FBR_INVOICE_NUMBER_LABELS", extraction.FBR_INVOICE_NUMBER_LABELS, None),
    "po_number": ("PO_NUMBER_LABELS", extraction.PO_NUMBER_LABELS, None),
}


# ---------- 2. The extra labels file: storage/custom_labels.json ----------


def labels_file():
    return config.STORAGE_DIR / "custom_labels.json"


def read_custom_labels():
    if not labels_file().exists():
        return {}
    return storage_service.read_json(labels_file())


def load_custom_labels():
    """Put the labels of custom_labels.json into the extraction label lists (the lists are changed in place)."""
    saved = read_custom_labels()
    for field, (list_name, label_list, normalize) in FIELD_LABELS.items():
        for label in saved.get(list_name, []):
            if label not in label_list:
                label_list.append(label)


def add_label(field, label):
    """('invoice_date', 'Dale') -> saves 'dale' in custom_labels.json and uses it from now on."""
    if field not in FIELD_LABELS:
        raise ServiceError("Labels can not be added for this field.", 400, "UNKNOWN_LABEL_FIELD")
    label = " ".join(label.lower().split())
    if len(label) < 2 or len(label) > 30 or not any(character.isalpha() for character in label):
        raise ServiceError("A label must be 2 to 30 characters and have a letter.", 400, "INVALID_LABEL")

    list_name, label_list, normalize = FIELD_LABELS[field]
    with file_lock:
        saved = read_custom_labels()
        if label not in saved.setdefault(list_name, []):
            saved[list_name].append(label)
            labels_file().parent.mkdir(parents=True, exist_ok=True)
            storage_service.write_json(labels_file(), saved)
    load_custom_labels()
    return {"field": field, "label": label}


# ---------- 3. Suggest a label from what the user corrected ----------


def suggest_labels(document_id, page_number):
    """The user typed 09-07-2026 for Invoice Date and the bill says 'Dale 09-07-2026'
    -> [{'field': 'invoice_date', 'label': 'dale', 'value': '2026-07-09'}]"""
    invoice = invoice_data_service.get_invoice(document_id, page_number)
    lines = ocr_service.get_page_result(document_id, page_number)["lines"]
    suggestions = []
    for field, (list_name, label_list, normalize) in FIELD_LABELS.items():
        value = invoice["values"].get(field)
        if not value or value == invoice["extracted"].get(field):
            continue
        label = find_label_of_value(lines, value, normalize)
        if label and not is_known_label(label, label_list):
            suggestions.append({"field": field, "label": label, "value": value})
    return suggestions


def find_label_of_value(lines, value, normalize):
    for line in lines:
        text = line["text"]
        label = text_before_value(text, value, normalize)
        if label is None:
            continue
        if label == "":
            label = text_next_to(lines, line)
        return clean_label(label)
    return None


def text_before_value(text, value, normalize):
    """'Dale 09-07-2026' -> 'Dale'.  '09-07-2026' -> ''.  'Inv No: 12' for value '99' -> None (not on this line)."""
    words = text.replace(":", ": ").replace("#", "# ").split()
    for start in range(len(words)):
        piece = " ".join(words[start:])
        same_text = piece.strip(" :#.").lower() == value.lower()
        same_date = normalize is not None and normalize(piece) == value
        if same_text or same_date:
            return " ".join(words[:start])
    return None


def text_next_to(lines, value_line):
    """The value is alone on its line: use the nearest text on its left in the same row, else the line above."""
    best = None
    for other in lines:
        if other is value_line or other["box"][2] > value_line["box"][0]:
            continue
        if abs(extraction.middle_y(other) - extraction.middle_y(value_line)) <= 12:
            if best is None or other["box"][2] > best["box"][2]:
                best = other
    if best is None:
        for other in lines:
            above = 0 < value_line["box"][1] - other["box"][1] <= 60
            if above and abs(other["box"][0] - value_line["box"][0]) <= 15:
                best = other
    return best["text"] if best else ""


def clean_label(text):
    label = " ".join(text.lower().strip(" :#.-").split())
    if len(label) < 2 or len(label) > 30 or not any(character.isalpha() for character in label):
        return None
    if any(character.isdigit() for character in label):
        return None
    return label


def is_known_label(label, label_list):
    for known in label_list:
        if label.startswith(known):
            return True
    return False
