"""Post to database, with a fake Oracle connection (the tests never reach a real database)."""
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
        if self.connection.refuse_with and "XXDA_INVOICE_HEADERS" in sql and sql.strip().startswith("INSERT"):
            raise oracledb.IntegrityError(f"ORA-00001: unique constraint (STM.{self.connection.refuse_with}) violated")
        if self.connection.fail_on and self.connection.fail_on in sql:
            raise oracledb.DatabaseError("ORA-12899: value too large for column")
        self.connection.statements.append((sql, dict(binds)))
        if "RETURNING INVOICE_ID" in sql:
            binds["new_invoice_id"].value = 501

    def executemany(self, sql, rows):
        for row in rows:
            check_binds(sql, row)
        if self.connection.fail_on and self.connection.fail_on in sql:
            raise oracledb.DatabaseError("ORA-12899: value too large for column")
        self.connection.statements.append((sql, rows))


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
    assert response.json()["data"]["status"] == "posted"
    assert response.json()["data"]["posting"]["staging_id"] == 501
    assert database.committed

    header_sql, header = database.statements[0]
    assert "INSERT INTO XXDA_INVOICE_HEADERS" in header_sql
    assert header["sale_invoice_no"] == "INV-1001"
    assert str(header["grand_total"]) == "1180.00"
    assert header["first_page"] == 1
    line_sql, lines = database.statements[1]                     # all lines in one executemany
    assert "INSERT INTO XXDA_INVOICE_LINES" in line_sql
    line = lines[0]
    assert line["invoice_id"] == 501 and line["line_no"] == 1
    assert str(line["quantity"]) == "10"


def test_posted_invoice_is_read_only(client, database):
    document_id, url = saved_invoice(client)
    client.post(f"{url}/post", json={"page": 1})
    assert client.post(f"{url}/post", json={"page": 1}).status_code == 409
    assert client.put(f"{url}/pages/1", json={"values": {}, "status": "draft"}).status_code == 409
    reread = client.post(f"{url}/extract")                      # Re-read works, but skips the posted invoice
    assert reread.status_code == 200
    assert reread.json()["data"]["invoices"][0]["status"] == "posted"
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


def test_failed_line_rolls_back_everything(client, monkeypatch):
    connection = FakeConnection(fail_on="XXDA_INVOICE_LINES")
    monkeypatch.setattr(oracle_db_service, "is_configured", lambda: True)
    monkeypatch.setattr(oracle_db_service, "get_connection", lambda: connection)
    document_id, url = saved_invoice(client)

    assert client.post(f"{url}/post", json={"page": 1}).status_code == 500
    assert connection.rolled_back and not connection.committed
    invoice = client.get(f"{url}/pages/1").json()["data"]
    assert invoice["status"] == "saved"                              # it can be posted again
    assert invoice["posting"]["last_error"] == "Writing to the database failed."


def test_oracle_switched_off(client):
    document_id, url = saved_invoice(client)
    assert client.post(f"{url}/post", json={"page": 1}).status_code == 503


def test_invoice_already_in_the_database(client, monkeypatch):
    connection = FakeConnection(refuse_with="XXDA_INV_HDR_DOC_UK")
    monkeypatch.setattr(oracle_db_service, "is_configured", lambda: True)
    monkeypatch.setattr(oracle_db_service, "get_connection", lambda: connection)
    document_id, url = saved_invoice(client)
    response = client.post(f"{url}/post", json={"page": 1})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ALREADY_IN_DATABASE"
    assert connection.rolled_back and not connection.committed
    assert client.get(f"{url}/pages/1").json()["data"]["status"] == "saved"


def test_every_form_field_has_a_bind():
    from app.services import invoice_extraction_service, invoice_posting_service
    assert list(invoice_posting_service.HEADER_FIELD_TO_BIND) == list(invoice_extraction_service.HEADER_FIELDS)
    assert list(invoice_posting_service.LINE_FIELD_TO_BIND) == list(invoice_extraction_service.LINE_FIELDS)
