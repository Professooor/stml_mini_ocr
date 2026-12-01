"""Post to matching, with a fake Oracle connection (the tests never reach a real database)."""
import oracledb
import pytest

from app.services import oracle_db_service
from conftest import BILL_PAGE, fake_ocr, upload_pdf


class FakeCursor:
    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def var(self, kind):
        return FakeVar()

    def execute(self, sql, binds):
        check_binds(sql, binds)
        if self.connection.refuse_with and "AP_INV_SCAN_H" in sql and sql.strip().startswith("INSERT"):
            raise oracledb.IntegrityError(f"ORA-00001: unique constraint (STM.{self.connection.refuse_with}) violated")
        if self.connection.fail_on and self.connection.fail_on in sql:
            raise oracledb.DatabaseError("ORA-12899: value too large for column")
        self.connection.statements.append((sql, dict(binds)))
        if "RETURNING SC_ID" in sql:
            binds["new_sc_id"].value = 501

    def executemany(self, sql, rows):
        for row in rows:
            check_binds(sql, row)
        if self.connection.fail_on and self.connection.fail_on in sql:
            raise oracledb.DatabaseError("ORA-12899: value too large for column")
        self.connection.statements.append((sql, rows))

    def callfunc(self, name, return_type, parameters):
        # Like VALIDATE_NTN in Oracle: remember the call and say "1 row updated".
        self.connection.statements.append((name, parameters))
        return 1


def bind_names(sql):
    """The :names in a SQL text, like Oracle finds them: ':seller_name, :tax_rate' -> {'seller_name', 'tax_rate'}."""
    names = set()
    for piece in sql.split(":")[1:]:
        name = ""
        for character in piece:
            if not (character.isalnum() or character == "_"):
                break
            name += character
        if name:
            names.add(name)
    return names


def check_binds(sql, binds):
    """Like the real driver: every :name in the SQL needs a value, and no value may be left over."""
    assert bind_names(sql) == set(binds), (bind_names(sql) ^ set(binds))


class FakeVar:
    value = None

    def getvalue(self):
        return [self.value]


class FakeConnection:
    def __init__(self, fail_on=None, refuse_with=None):
        self.fail_on = fail_on
        self.refuse_with = refuse_with          # a constraint name: Oracle refuses the header row
        self.statements = []
        self.committed = False
        self.rolled_back = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return FakeCursor(self)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True


@pytest.fixture
def database(monkeypatch):
    """Oracle switched on, with a fake connection instead of a real one."""
    connection = FakeConnection()
    monkeypatch.setattr(oracle_db_service, "is_configured", lambda: True)
    monkeypatch.setattr(oracle_db_service, "get_connection", lambda: connection)
    return connection


def saved_invoice(client):
    """A document whose page 1 is a saved invoice, ready to post."""
    document_id = upload_pdf(client, [["x"]])
    fake_ocr(document_id, [BILL_PAGE])
    url = f"/api/documents/{document_id}/invoice-data"
    client.put(f"{url}/pages/1", json={"values": {}, "status": "saved"})
    return document_id, url


def test_post_writes_header_and_lines_in_one_transaction(client, database):
    document_id, url = saved_invoice(client)
    response = client.post(f"{url}/post", json={"page": 1})
    assert response.status_code == 200
    assert response.json()["data"]["transferred"] == "Y"
    assert response.json()["data"]["status"] == "saved"
    assert response.json()["data"]["posting"]["staging_id"] == 501
    assert database.committed

    header_sql, header = database.statements[0]
    assert "INSERT INTO AP_INV_SCAN_H" in header_sql
    assert header["invoice_no"] == "INV-1001"
    assert str(header["value_incl_tax"]) == "1180.00"
    assert header["first_page"] == 1
    assert (header["org_id"], header["resp_id"], header["user_id"]) == (114, 64185, 6634)
    assert header["login_id"] == -1                                  # LAST_UPDATE_LOGIN
    assert 0 <= header["ocr_seconds_ago"] < 60                    # the time itself comes from the database
    line_sql, lines = database.statements[1]                     # all lines in one executemany
    assert "INSERT INTO AP_INV_SCAN_L" in line_sql
    line = lines[0]
    assert line["sc_id"] == 501 and line["line_no"] == 1
    assert str(line["quantity"]) == "10"
    assert line["line_source"] == "OCR" and line["source_page"] == 1


def test_post_runs_the_ntn_check_after_the_commit(client, database):
    document_id, url = saved_invoice(client)
    client.post(f"{url}/post", json={"page": 1})
    name, parameters = database.statements[-1]           # the last thing sent to Oracle
    assert name == "STM_CUST.STM_INV_SCAN_PKG.VALIDATE_NTN"
    assert parameters == [501]                           # 501 = the new SC_ID


def test_line_source_tells_who_wrote_the_line():
    from app.services.invoice_posting_service import find_line_source
    extracted = [{"description": "Carton", "quantity": "10"}, {"description": "Tape", "quantity": None}]
    assert find_line_source({"description": "Tape", "quantity": ""}, 1, extracted) == "OCR"        # only moved up
    assert find_line_source({"description": "Carton", "quantity": "12"}, 1, extracted) == "EDITED"
    assert find_line_source({"description": "Polybag", "quantity": "5"}, 3, extracted) == "ADDED"


def test_two_posts_at_the_same_moment_save_one_invoice(client, database, monkeypatch):
    import threading
    import time
    from conftest import TEST_USER
    from app import current_login
    from app.errors import ServiceError
    from app.services import invoice_posting_service
    document_id, url = saved_invoice(client)
    real_save = invoice_posting_service.save_to_database

    def slow_save(header, lines):
        time.sleep(0.3)                                          # the second click comes while this one is busy
        return real_save(header, lines)

    monkeypatch.setattr(invoice_posting_service, "save_to_database", slow_save)

    def post():
        try:
            current_login.set_login(TEST_USER["responsibility"])      # a new thread starts without a login
            invoice_posting_service.post_invoice(document_id, 1)
        except ServiceError:
            pass                                                 # "already posted": what we want for the second

    clicks = [threading.Thread(target=post), threading.Thread(target=post)]
    for click in clicks:
        click.start()
    for click in clicks:
        click.join()
    headers = [sql for sql, binds in database.statements if "AP_INV_SCAN_H" in sql]
    assert len(headers) == 1


def test_invoice_posted_before_y_and_n_stays_locked(client, database):
    from app.services import invoice_data_service, storage_service
    document_id, url = saved_invoice(client)
    path = invoice_data_service.file_path(document_id)
    data = storage_service.read_json(path)
    data["invoices"][0]["status"] = "posted"                         # how an older version wrote it
    del data["invoices"][0]["transferred"]
    storage_service.write_json(path, data)
    assert client.post(f"{url}/post", json={"page": 1}).status_code == 409
    assert client.delete(f"/api/documents/{document_id}").status_code == 409


def test_posted_invoice_is_read_only(client, database):
    document_id, url = saved_invoice(client)
    client.post(f"{url}/post", json={"page": 1})
    assert client.post(f"{url}/post", json={"page": 1}).status_code == 409
    assert client.put(f"{url}/pages/1", json={"values": {}, "status": "draft"}).status_code == 409
    reread = client.post(f"{url}/extract")                      # Re-read works, but skips the posted invoice
    assert reread.status_code == 200
    assert reread.json()["data"]["invoices"][0]["transferred"] == "Y"
    assert client.post(f"/api/documents/{document_id}/convert?dpi=200").status_code == 409
    assert client.delete(f"/api/documents/{document_id}").status_code == 409


def test_only_saved_invoices_can_be_posted(client, database):
    document_id = upload_pdf(client, [["x"]])
    fake_ocr(document_id, [BILL_PAGE])
    response = client.post(f"/api/documents/{document_id}/invoice-data/post", json={"page": 1})
    assert response.status_code == 409
    assert database.statements == []


def test_wrong_number_never_reaches_the_database(client, database):
    document_id, url = saved_invoice(client)
    client.put(f"{url}/pages/1", json={"values": {"total_due": "abc"}, "status": "saved"})
    assert client.post(f"{url}/post", json={"page": 1}).status_code == 422
    assert database.statements == []


def test_too_long_text_never_reaches_the_database(client, database):
    # Words in the HS Code column (12 characters in Oracle) once made Oracle refuse the whole invoice.
    document_id, url = saved_invoice(client)
    line_item = {"description": "Machine oil", "hs_code": "MACHINE CIL (WHITE OIL)", "quantity": "10",
                 "rate": "100", "amount": "1000"}
    client.put(f"{url}/pages/1", json={"values": {}, "status": "saved", "line_items": [line_item]})

    response = client.post(f"{url}/post", json={"page": 1})
    assert response.status_code == 422
    assert "HS Code of line 1 is too long" in response.json()["error"]["message"]
    assert database.statements == []


def test_failed_line_rolls_back_everything(client, monkeypatch):
    connection = FakeConnection(fail_on="AP_INV_SCAN_L")
    monkeypatch.setattr(oracle_db_service, "is_configured", lambda: True)
    monkeypatch.setattr(oracle_db_service, "get_connection", lambda: connection)
    document_id, url = saved_invoice(client)

    assert client.post(f"{url}/post", json={"page": 1}).status_code == 500
    assert connection.rolled_back and not connection.committed
    invoice = client.get(url).json()["data"]["invoices"][0]
    assert invoice["status"] == "saved"                              # it can be posted again
    assert invoice["transferred"] == "N"
    assert invoice["posting"]["last_error"] == "Writing to the database failed."


def test_oracle_switched_off(client):
    document_id, url = saved_invoice(client)
    assert client.post(f"{url}/post", json={"page": 1}).status_code == 503


def test_invoice_already_in_the_database(client, monkeypatch):
    connection = FakeConnection(refuse_with="AP_INV_SCAN_H_DOC_UK")
    monkeypatch.setattr(oracle_db_service, "is_configured", lambda: True)
    monkeypatch.setattr(oracle_db_service, "get_connection", lambda: connection)
    document_id, url = saved_invoice(client)
    response = client.post(f"{url}/post", json={"page": 1})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ALREADY_IN_DATABASE"
    assert connection.rolled_back and not connection.committed
    assert client.get(url).json()["data"]["invoices"][0]["status"] == "saved"


def test_every_form_field_has_a_bind():
    from app.services import invoice_extraction_service, invoice_posting_service
    assert list(invoice_posting_service.HEADER_FIELD_TO_BIND) == list(invoice_extraction_service.HEADER_FIELDS)
    assert list(invoice_posting_service.LINE_FIELD_TO_BIND) == list(invoice_extraction_service.LINE_FIELDS)
