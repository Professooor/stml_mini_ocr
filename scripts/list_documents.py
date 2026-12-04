import json
from pathlib import Path

DOCUMENTS = Path(__file__).resolve().parent.parent / "storage" / "documents"


def read_json(path):
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as file:
        return json.load(file)


print(f"{'FOLDER':18} {'FILE':32} {'PAGE':4} {'INVOICE NO':16} {'SUPPLIER':28} STATUS")
print("-" * 112)

for folder in sorted(DOCUMENTS.iterdir()):
    if not folder.is_dir():
        continue
    document = read_json(folder / "document.json")
    invoice_data = read_json(folder / "invoice_data.json")
    file_name = document.get("original_filename", "")[:32]
    invoices = invoice_data.get("invoices", [])

    if not invoices:
        print(f"{folder.name:18} {file_name:32} {'':4} {'':16} {'':28} (no invoice data)")
        continue

    for invoice in invoices:
        values = invoice.get("values") or {}
        number = (values.get("invoice_number") or "")[:16]
        supplier = (values.get("vendor_name") or "")[:28]
        print(f"{folder.name:18} {file_name:32} {invoice.get('page', ''):<4} {number:16} {supplier:28} {invoice.get('status', '')}")
