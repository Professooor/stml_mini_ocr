from app.services import label_learning_service, invoice_extraction_service
from conftest import line


def test_suggests_the_label_next_to_a_corrected_value():
    lines = [line("Bill Ref 0012", 100, 100, 400, 130), line("Dole 09-07-2026", 100, 200, 400, 230)]
    list_name, check = label_learning_service.FIELD_LABELS["invoice_date"]
    assert label_learning_service.find_label_of_value(lines, "2026-07-09", check) == "dole"


def test_a_known_label_is_not_suggested():
    label_list = invoice_extraction_service.INVOICE_NUMBER_LABELS
    assert label_learning_service.is_known_label("invoice no", label_list)
    assert not label_learning_service.is_known_label("zzz no", label_list)


def test_added_label_is_written_in_the_code_and_used(tmp_path, monkeypatch):
    # write into a copy of the code file, never into the real one
    copy = tmp_path / "invoice_extraction_service.py"
    copy.write_text(label_learning_service.code_file().read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(label_learning_service, "code_file", lambda: copy)

    lines = [line("Zzzq No: 4455", 100, 100, 400, 130)]
    labels = invoice_extraction_service.INVOICE_NUMBER_LABELS
    assert invoice_extraction_service.extract_fields(lines)["invoice_number"] is None
    try:
        label_learning_service.add_label("invoice_number", "Zzzq No")
        assert invoice_extraction_service.extract_fields(lines)["invoice_number"] == "4455"
        code = copy.read_text(encoding="utf-8")
        start = code.find("INVOICE_NUMBER_LABELS = [")
        assert '"zzzq no"]' in code[start:code.find("]", start) + 1]
    finally:
        labels.remove("zzzq no")
