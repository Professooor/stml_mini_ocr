import logging
import secrets
import time

import oracledb

from app.errors import ServiceError
from app.services import oracle_db_service

logger = logging.getLogger(__name__)

SESSION_SECONDS = 8 * 60 * 60
_sessions = {}

RESPONSIBILITIES_SQL = """
    SELECT DISTINCT u.user_id, r.responsibility_id, r.application_id, r.responsibility_name,
           oa.organization_id, ood.organization_code, ood.organization_name
      FROM apps.fnd_flex_values_vl fl,
           apps.fnd_responsibility_vl r,
           apps.fnd_user_resp_groups_all ur,
           apps.fnd_user u,
           apps.org_access_v oa,
           apps.org_organization_definitions ood
     WHERE fl.flex_value_set_id = 1049752
       AND fl.flex_value = TO_CHAR(r.responsibility_id)
       AND fl.enabled_flag = 'Y'
       AND r.application_id = ur.responsibility_application_id
       AND r.responsibility_id = ur.responsibility_id
       AND ur.user_id = u.user_id
       AND u.user_name = :username
       AND r.application_id = oa.resp_application_id
       AND r.responsibility_id = oa.responsibility_id
       AND oa.organization_id = ood.organization_id
       AND (u.end_date IS NULL OR u.end_date > SYSDATE)
       AND (r.end_date IS NULL OR r.end_date > SYSDATE)
       AND (ur.end_date IS NULL OR ur.end_date > SYSDATE)
       AND (ur.start_date IS NULL OR ur.start_date <= SYSDATE)
       AND (oa.disable_date IS NULL OR oa.disable_date > SYSDATE)
     ORDER BY r.responsibility_name, ood.organization_code
"""


def login(username, password):
    username = username.strip().upper()
    try:
        with oracle_db_service.get_connection() as connection:
            cursor = connection.cursor()
            answer = cursor.callfunc(
                "APPS.XXSTM_VALIDATE_EBS_LOGIN",
                oracledb.DB_TYPE_VARCHAR,
                [username, password],
            )
            connection.commit()
    except oracledb.Error as error:
        logger.error("Login check failed: %s", error)
        raise ServiceError(
            "Could not check the login.", 503, "LOGIN_CHECK_FAILED"
        ) from error

    if answer != "Y":
        raise ServiceError("Wrong username or password.", 401, "LOGIN_FAILED")

    token = secrets.token_urlsafe(32)
    _sessions[token] = {
        "username": username,
        "responsibility": None,
        "expires": time.time() + SESSION_SECONDS,
    }
    return token


def get_user(token):
    user = _sessions.get(token)
    if user is None:
        return None
    if user["expires"] < time.time():
        logout(token)
        return None
    return user


def logout(token):
    _sessions.pop(token, None)


def get_responsibilities(user):
    try:
        with oracle_db_service.get_connection() as connection:
            cursor = connection.cursor()
            cursor.execute(RESPONSIBILITIES_SQL, {"username": user["username"]})
            rows = cursor.fetchall()
    except oracledb.Error as error:
        logger.error("Reading responsibilities failed: %s", error)
        raise ServiceError(
            "Could not read your responsibilities.", 503, "RESPONSIBILITIES_FAILED"
        ) from error

    responsibilities = []
    for (
        user_id,
        responsibility_id,
        application_id,
        name,
        org_id,
        org_code,
        org_name,
    ) in rows:
        responsibilities.append(
            {
                "choice": f"{application_id}:{responsibility_id}:{org_id}",
                "user_id": user_id,
                "responsibility_id": responsibility_id,
                "application_id": application_id,
                "name": name,
                "org_id": org_id,
                "org_code": org_code,
                "org_name": org_name,
            }
        )
    return responsibilities


def check_match_type(match_type):
    if match_type not in ("P", "O"):
        raise ServiceError("Select PO Matching or Others.", 400, "MATCH_TYPE_INVALID")


def change_match_type(user, match_type):
    """Switch PO Matching <-> Others without logging in again. Same responsibility and org."""
    check_match_type(match_type)
    if user["responsibility"] is None:
        raise ServiceError("Select a responsibility first.", 400, "RESPONSIBILITY_NOT_SELECTED")
    user["responsibility"]["match_type"] = match_type


def select_responsibility(user, choice, match_type):
    check_match_type(match_type)

    for responsibility in get_responsibilities(user):
        if responsibility["choice"] == choice:
            responsibility["match_type"] = match_type
            user["responsibility"] = responsibility
            return
    raise ServiceError(
        "You do not have this responsibility.", 403, "RESPONSIBILITY_NOT_ALLOWED"
    )
