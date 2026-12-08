import copy

import pytest

from app.errors import ServiceError
from app.services import login_service
from tests.conftest import TEST_USER


def own_user(monkeypatch):
    user = copy.deepcopy(TEST_USER)
    monkeypatch.setattr(login_service, "get_user", lambda token: user)
    return user


def test_match_type_changes_without_a_new_login(monkeypatch):
    user = own_user(monkeypatch)
    login_service.change_match_type(user, "O")
    assert user["responsibility"]["match_type"] == "O"
    assert user["responsibility"]["org_id"] == 114


def test_wrong_match_type_is_refused(monkeypatch):
    user = own_user(monkeypatch)
    with pytest.raises(ServiceError):
        login_service.change_match_type(user, "S")
    assert user["responsibility"]["match_type"] == "P"


def test_switch_button_changes_the_type_and_stays_on_validation(client, monkeypatch):
    user = own_user(monkeypatch)
    response = client.post("/match-type", data={"match_type": "O"}, headers={"referer": "http://x/validation/25"},
                           follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].endswith("/validation")
    assert user["responsibility"]["match_type"] == "O"
