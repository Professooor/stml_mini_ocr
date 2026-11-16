"""Open a connection to the Oracle database (python-oracledb).

This file only connects. What is saved, and how, is in invoice_posting_service.py.
The connection details (user, password, DSN) come from the .env file. The password is never written to the log.
"""
import logging
import sys
import threading

import oracledb

from app import config
from app.errors import ServiceError

logger = logging.getLogger(__name__)

# Thick mode (Oracle Instant Client) may be switched on only once while the app runs.
_thick_mode_lock = threading.Lock()
_thick_mode_on = False


def is_configured():
    """True when .env switches Oracle on and fills in the user, the password and the DSN."""
    return bool(config.ORACLE_ENABLED and config.ORACLE_USER and config.ORACLE_PASSWORD and config.ORACLE_DSN)


def get_connection():
    """Open a new connection to Oracle. Use it as 'with get_connection() as connection:' so it is always closed."""
    if not is_configured():
        raise ServiceError("The database is not set up. Fill in the ORACLE_ values in .env.", 503, "ORACLE_NOT_CONFIGURED")
    try:
        switch_on_thick_mode()
        return oracledb.connect(user=config.ORACLE_USER, password=config.ORACLE_PASSWORD, dsn=config.ORACLE_DSN,
                                tcp_connect_timeout=config.ORACLE_CONNECT_TIMEOUT)
    except oracledb.Error as error:
        logger.error("Oracle connection to %s as %s failed: %s", config.ORACLE_DSN, config.ORACLE_USER, error)
        raise ServiceError("Could not connect to the Oracle database.", 503, "ORACLE_CONNECTION_FAILED") from error


def switch_on_thick_mode():
    """Use the Oracle Instant Client when .env gives its folder (ORACLE_CLIENT_LIB_DIR). Done only once."""
    global _thick_mode_on
    if not config.ORACLE_CLIENT_LIB_DIR:
        return                                 # no folder: "thin" mode, no Instant Client needed
    with _thick_mode_lock:
        if _thick_mode_on:
            return
        if sys.platform == "win32":
            oracledb.init_oracle_client(lib_dir=config.ORACLE_CLIENT_LIB_DIR, config_dir=config.ORACLE_CONFIG_DIR or None)
        else:
            # Linux: the Instant Client is found through ldconfig (README step 1), not through the folder.
            oracledb.init_oracle_client(config_dir=config.ORACLE_CONFIG_DIR or None)
        _thick_mode_on = True


def check_connection():
    """A harmless SELECT to prove the connection works (used by scripts/check_oracle_connection.py)."""
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT SYS_CONTEXT('USERENV', 'DB_NAME'), SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') FROM DUAL")
        database, schema = cursor.fetchone()
        return {"version": connection.version, "database": database, "schema": schema}
