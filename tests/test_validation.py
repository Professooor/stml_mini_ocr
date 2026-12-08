import oracledb

from app.services import validation_service

HEADER = {"sc_id": 7, "sc_vendor_name": "ABC Traders", "sc_invoice_no": "INV-1"}
LINE = {"sc_line_no": 1, "sc_desc": "Carton"}


def fake_database(monkeypatch, headers, posted=()):
    asked = []

    def read_rows(sql, values):
        asked.append((sql, values))
        if sql == validation_service.LINES_SQL:
            return [dict(LINE)]
        if sql == validation_service.FIND_POSTED_SQL:
            return list(posted)
        return [dict(header) for header in headers]

    monkeypatch.setattr(validation_service, "read_rows", read_rows)
    return asked


def test_list_shows_the_invoices_of_the_login_org(client, monkeypatch):
    asked = fake_database(monkeypatch, [HEADER])
    response = client.get("/api/validation")
    assert response.json()["data"] == [dict(HEADER, locked_by=None)]
    assert asked == [(validation_service.LIST_SQL, {"org_id": 114, "match_type": "P"})]


def test_invoice_comes_with_its_lines(client, monkeypatch):
    asked = fake_database(monkeypatch, [HEADER])
    data = client.get("/api/validation/7").json()["data"]
    assert data["sc_vendor_name"] == "ABC Traders"
    assert data["lines"] == [LINE]
    assert asked[0][1] == {"sc_id": 7, "org_id": 114, "match_type": "P"}


def test_unknown_invoice_is_not_found(client, monkeypatch):
    fake_database(monkeypatch, [])
    assert client.get("/api/validation/99").status_code == 404


def test_without_a_database_the_page_gets_a_clear_error(client):
    assert client.get("/api/validation").status_code == 503


def test_batches_are_of_the_login_org(client, monkeypatch):
    asked = fake_database(monkeypatch, [])
    assert client.get("/api/validation/batches").status_code == 200
    assert asked == [(validation_service.BATCHES_SQL, {"org_id": 114})]


def test_suppliers_are_the_ones_with_a_site_in_the_login_org(client, monkeypatch):
    asked = fake_database(monkeypatch, [])
    assert client.get("/api/validation/suppliers").status_code == 200
    assert asked == [(validation_service.SUPPLIERS_SQL, {"org_id": 114})]


def test_sites_are_of_one_supplier_in_the_login_org(client, monkeypatch):
    asked = fake_database(monkeypatch, [])
    assert client.get("/api/validation/suppliers/4521/sites").status_code == 200
    assert asked == [(validation_service.SITE_SQL, {"org_id": 114, "vendor_id": 4521})]


def test_currencies_are_the_enabled_ones_of_oracle_ebs(client, monkeypatch):
    asked = fake_database(monkeypatch, [])
    assert client.get("/api/validation/currencies").status_code == 200
    assert asked == [(validation_service.CURRENCIES_SQL, {})]


def test_each_sql_gets_exactly_its_bind_names():
    assert ":org_id" in validation_service.SUPPLIERS_SQL
    assert ":org_id" in validation_service.SITE_SQL and ":vendor_id" in validation_service.SITE_SQL


SUPPLIER = {"vendor_id": 4521, "party_id": 9981, "vendor_name": "Quetta Textile Mills Limited",
            "ntn": "1234567-8", "strn": "1234567890123"}
NO_SITE = {"vendor_id": 5000, "party_id": 9990, "vendor_name": "ABC Traders", "ntn": None, "strn": None}
SITES = {4521: [{"vendor_site_id": 7012, "vendor_site_code": "LAHORE", "party_site_id": 33150},
                {"vendor_site_id": 7013, "vendor_site_code": "KARACHI", "party_site_id": 33151}],
         5000: []}


def fake_lists(monkeypatch):
    saved = []
    monkeypatch.setattr(validation_service, "list_batches",
                        lambda: [{"batch_id": 878030, "batch_name": "JAN-2026"}])
    monkeypatch.setattr(validation_service, "list_suppliers", lambda: [dict(SUPPLIER), dict(NO_SITE)])
    monkeypatch.setattr(validation_service, "list_sites", lambda vendor_id: [dict(s) for s in SITES[vendor_id]])
    monkeypatch.setattr(validation_service, "list_currencies",
                        lambda: [{"currency_code": "PKR"}, {"currency_code": "USD"}])
    monkeypatch.setattr(validation_service, "write_rows",
                        lambda rows: saved.extend(values for sql, values in rows))
    return saved


def test_save_writes_the_batch_and_the_supplier_with_its_site_ids_and_numbers(client, monkeypatch):
    fake_database(monkeypatch, [HEADER])
    saved = fake_lists(monkeypatch)
    body = {"batch_name": "JAN-2026", "vendor_name": "Quetta Textile Mills Limited", "vendor_site_code": "LAHORE",
            "currency_code": "PKR"}
    assert client.put("/api/validation/7", json=body).status_code == 200
    assert saved == [{"sc_id": 7, "org_id": 114, "batch_id": 878030, "batch_name": "JAN-2026",
                      "vendor_id": 4521, "party_id": 9981, "currency_code": "PKR", "vendor_name": "Quetta Textile Mills Limited",
                      "ntn": "1234567-8", "strn": "1234567890123",
                      "invoice_num": None, "invoice_date": None, "fbr_invoice_no": None,
                      "vendor_site_id": 7012, "vendor_site_code": "LAHORE", "party_site_id": 33150,
                      "user_id": 6634, "login_id": -1}]


def test_save_takes_the_ids_of_the_chosen_site(client, monkeypatch):
    fake_database(monkeypatch, [HEADER])
    saved = fake_lists(monkeypatch)
    body = {"batch_name": "", "vendor_name": "Quetta Textile Mills Limited", "vendor_site_code": "KARACHI"}
    assert client.put("/api/validation/7", json=body).status_code == 200
    assert saved[0]["vendor_site_id"] == 7013 and saved[0]["party_site_id"] == 33151


def test_save_of_a_supplier_without_a_site_in_the_org(client, monkeypatch):
    fake_database(monkeypatch, [HEADER])
    saved = fake_lists(monkeypatch)
    body = {"batch_name": "", "vendor_name": "ABC Traders", "vendor_site_code": ""}
    assert client.put("/api/validation/7", json=body).status_code == 200
    assert saved[0]["vendor_id"] == 5000 and saved[0]["vendor_site_id"] is None


def test_save_without_a_batch_empties_both_columns(client, monkeypatch):
    fake_database(monkeypatch, [HEADER])
    saved = fake_lists(monkeypatch)
    assert client.put("/api/validation/7", json={"batch_name": ""}).status_code == 200
    assert saved[0]["batch_id"] is None and saved[0]["batch_name"] is None


def test_save_without_a_supplier_empties_its_columns(client, monkeypatch):
    fake_database(monkeypatch, [HEADER])
    saved = fake_lists(monkeypatch)
    assert client.put("/api/validation/7", json={"batch_name": "JAN-2026"}).status_code == 200
    for key in ["vendor_id", "party_id", "vendor_name", "ntn", "strn",
                "vendor_site_id", "vendor_site_code", "party_site_id"]:
        assert saved[0][key] is None


def test_batch_that_is_not_in_the_list_is_refused(client, monkeypatch):
    saved = fake_lists(monkeypatch)
    assert client.put("/api/validation/7", json={"batch_name": "OTHER"}).status_code == 422
    assert saved == []


def test_supplier_that_is_not_in_the_list_is_refused(client, monkeypatch):
    saved = fake_lists(monkeypatch)
    body = {"batch_name": "", "vendor_name": "Typed By Hand Ltd", "vendor_site_code": ""}
    assert client.put("/api/validation/7", json=body).status_code == 422
    assert saved == []


def test_site_that_is_not_of_the_supplier_is_refused(client, monkeypatch):
    saved = fake_lists(monkeypatch)
    body = {"batch_name": "", "vendor_name": "Quetta Textile Mills Limited", "vendor_site_code": "QUETTA"}
    assert client.put("/api/validation/7", json=body).status_code == 422
    assert saved == []


def test_supplier_with_sites_needs_one_of_them(client, monkeypatch):
    saved = fake_lists(monkeypatch)
    body = {"batch_name": "", "vendor_name": "Quetta Textile Mills Limited", "vendor_site_code": ""}
    assert client.put("/api/validation/7", json=body).status_code == 422
    assert saved == []


def test_site_without_a_supplier_is_refused(client, monkeypatch):
    saved = fake_lists(monkeypatch)
    body = {"batch_name": "", "vendor_name": "", "vendor_site_code": "LAHORE"}
    assert client.put("/api/validation/7", json=body).status_code == 422
    assert saved == []


def test_save_without_a_currency_empties_its_column(client, monkeypatch):
    fake_database(monkeypatch, [HEADER])
    saved = fake_lists(monkeypatch)
    assert client.put("/api/validation/7", json={"batch_name": ""}).status_code == 200
    assert saved[0]["currency_code"] is None


def test_currency_that_is_not_in_the_list_is_refused(client, monkeypatch):
    saved = fake_lists(monkeypatch)
    body = {"batch_name": "", "currency_code": "RS"}
    assert client.put("/api/validation/7", json=body).status_code == 422
    assert saved == []


# ---------- Transfer to EBS: APPS.AP_INV_SCAN_POST ----------

class FakeProcedureConnection:
    def __init__(self, error_text=None):
        self.calls = []
        self.error_text = error_text

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return self

    def callproc(self, name, parameters):
        if self.error_text:
            raise oracledb.DatabaseError(self.error_text)
        self.calls.append((name, parameters))


def fake_procedure(monkeypatch, error_text=None):
    connection = FakeProcedureConnection(error_text)
    monkeypatch.setattr(validation_service.oracle_db_service, "get_connection", lambda: connection)
    return connection


def test_transfer_runs_the_procedure_with_the_invoice_and_the_login_user(client, monkeypatch):
    fake_database(monkeypatch, [HEADER])
    connection = fake_procedure(monkeypatch)
    response = client.post("/api/validation/7/transfer")
    assert response.status_code == 200
    assert connection.calls == [("APPS.AP_INV_SCAN_POST", [7, 6634])]


def test_invoice_sent_before_is_not_sent_again(client, monkeypatch):
    fake_database(monkeypatch, [dict(HEADER, ebs_transfer_flag="Y")])
    connection = fake_procedure(monkeypatch)
    assert client.post("/api/validation/7/transfer").status_code == 409
    assert connection.calls == []


def test_the_procedure_check_is_shown_to_the_user(client, monkeypatch):
    fake_database(monkeypatch, [HEADER])
    fake_procedure(monkeypatch, "ORA-20003: Fill the EBS Site, then press Save Matching.\nORA-06512: at line 1")
    response = client.post("/api/validation/7/transfer")
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Fill the EBS Site, then press Save Matching."


def test_another_oracle_error_gives_a_clear_message(client, monkeypatch):
    fake_database(monkeypatch, [HEADER])
    fake_procedure(monkeypatch, "ORA-12170: TNS:Connect timeout occurred")
    response = client.post("/api/validation/7/transfer")
    assert response.status_code == 503
    assert response.json()["error"]["message"] == "Could not send the invoice to EBS."


def test_unknown_invoice_is_not_sent(client, monkeypatch):
    fake_database(monkeypatch, [])
    connection = fake_procedure(monkeypatch)
    assert client.post("/api/validation/99/transfer").status_code == 404
    assert connection.calls == []


def test_invoice_sent_to_ebs_cannot_be_saved(client, monkeypatch):
    fake_database(monkeypatch, [dict(HEADER, ebs_transfer_flag="Y")])
    saved = fake_lists(monkeypatch)
    assert client.put("/api/validation/7", json={"batch_name": "JAN-2026"}).status_code == 409
    assert saved == []


def test_procedure_message_keeps_only_the_sentence():
    assert validation_service.procedure_message(
        "ORA-20007: Fill every EBS column on line(s) 2, 4.\nORA-06512: at \"APPS.AP_INV_SCAN_POST\", line 9"
    ) == "Fill every EBS column on line(s) 2, 4."
    assert validation_service.procedure_message("ORA-00942: table or view does not exist") == ""
    assert validation_service.procedure_message("") == ""


def test_posted_invoice_gives_its_invoice_id(client, monkeypatch):
    asked = fake_database(monkeypatch, [], posted=[{"invoice_id": 123456, "sc_id": "20"}])
    response = client.get("/api/validation/posted", params={"vendor_id": 4521, "invoice_num": " 329 "})
    assert response.status_code == 200
    assert response.json()["data"] == {"invoice_id": 123456, "sc_id": "20"}
    assert asked == [(validation_service.FIND_POSTED_SQL, {"invoice_num": "329", "vendor_id": 4521, "org_id": 114})]


def test_invoice_not_in_ebs_gives_none(client, monkeypatch):
    fake_database(monkeypatch, [])
    response = client.get("/api/validation/posted", params={"vendor_id": 4521, "invoice_num": "329"})
    assert response.json()["data"] == {"invoice_id": None, "sc_id": None}


def test_posted_sql_uses_the_ebs_unique_key():
    assert "APPS.AP_INVOICES_ALL" in validation_service.FIND_POSTED_SQL
    for name in (":org_id", ":vendor_id", ":invoice_num"):
        assert name in validation_service.FIND_POSTED_SQL


POSTED = [{"invoice_id": 123456, "sc_id": "20"}]


def test_invoice_already_in_ebs_cannot_be_saved(client, monkeypatch):
    fake_database(monkeypatch, [HEADER], posted=POSTED)
    saved = fake_lists(monkeypatch)
    body = {"batch_name": "", "vendor_name": "Quetta Textile Mills Limited", "vendor_site_code": "LAHORE"}
    response = client.put("/api/validation/7", json=body)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVOICE_ALREADY_POSTED"
    assert "123456" in response.json()["error"]["message"]
    assert saved == []


def test_invoice_already_in_ebs_is_not_sent(client, monkeypatch):
    fake_database(monkeypatch, [dict(HEADER, ebs_vendor_id=4521)], posted=POSTED)
    connection = fake_procedure(monkeypatch)
    assert client.post("/api/validation/7/transfer").status_code == 409
    assert connection.calls == []


def test_invoice_not_in_ebs_is_sent(client, monkeypatch):
    fake_database(monkeypatch, [dict(HEADER, ebs_vendor_id=4521)])
    connection = fake_procedure(monkeypatch)
    assert client.post("/api/validation/7/transfer").status_code == 200
    assert connection.calls == [("APPS.AP_INV_SCAN_POST", [7, 6634])]


def test_old_matching_link_goes_to_validation(client):
    response = client.get("/matching/7", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].endswith("/validation/7")
    response = client.get("/matching", follow_redirects=False)
    assert response.headers["location"].endswith("/validation")
