from app.services import custom_label_service, invoice_extraction_service
from conftest import line


def test_suggests_the_label_next_to_a_corrected_value():
    lines = [line("Bill Ref 0012", 100, 100, 400, 130), line("Dole 09-07-2026", 100, 200, 400, 230)]
    list_name, label_list, normalize = custom_label_service.FIELD_LABELS["invoice_date"]
    assert custom_label_service.find_label_of_value(lines, "2026-07-09", normalize) == "dole"


def test_a_known_label_is_not_suggested():
    label_list = invoice_extraction_service.INVOICE_NUMBER_LABELS
    assert custom_label_service.is_known_label("invoice no", label_list)
    assert not custom_label_service.is_known_label("zzz no", label_list)


def test_added_label_is_used_by_the_extraction():
    lines = [line("Zzzq No: 4455", 100, 100, 400, 130)]
    labels = invoice_extraction_service.INVOICE_NUMBER_LABELS
    assert invoice_extraction_service.extract_fields(lines)["invoice_number"] is None
    try:
        custom_label_service.add_label("invoice_number", "Zzzq No")
        assert invoice_extraction_service.extract_fields(lines)["invoice_number"] == "4455"
    finally:
        labels.remove("zzzq no")
