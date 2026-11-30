import logging
import sys
import threading

import oracledb

from app import config
from app.errors import ServiceError

logger = logging.getLogger(__name__)

_thick_mode_lock = threading.Lock()
_thick_mode_on = False

_pool = None
_pool_lock = threading.Lock()


def is_configured():
    return bool(config.ORACLE_ENABLED and config.ORACLE_USER and config.ORACLE_PASSWORD and config.ORACLE_DSN)


def get_connection():
    if not is_configured():
        raise ServiceError("The database is not set up. Fill in the ORACLE_ values in .env.", 503, "ORACLE_NOT_CONFIGURED")
    try:
        return get_pool().acquire()
    except oracledb.Error as error:
        logger.error("Oracle connection to %s as %s failed: %s", config.ORACLE_DSN, config.ORACLE_USER, error)
        raise ServiceError("Could not connect to the Oracle database.", 503, "ORACLE_CONNECTION_FAILED") from error


def get_pool():
    global _pool
    with _pool_lock:
        if _pool is None:
            switch_on_thick_mode()
            _pool = oracledb.create_pool(user=config.ORACLE_USER, password=config.ORACLE_PASSWORD,
                                         dsn=config.ORACLE_DSN, tcp_connect_timeout=config.ORACLE_CONNECT_TIMEOUT,
                                         min=1, max=8, increment=1,
                                         getmode=oracledb.POOL_GETMODE_TIMEDWAIT, wait_timeout=30000)
        return _pool


def switch_on_thick_mode():
    global _thick_mode_on
    if not config.ORACLE_CLIENT_LIB_DIR:
        return
    with _thick_mode_lock:
        if _thick_mode_on:
            return
        if sys.platform == "win32":
            oracledb.init_oracle_client(lib_dir=config.ORACLE_CLIENT_LIB_DIR, config_dir=config.ORACLE_CONFIG_DIR or None)
        else:
            oracledb.init_oracle_client(config_dir=config.ORACLE_CONFIG_DIR or None)
        _thick_mode_on = True


def check_connection():
    with get_connection() as connection:
        cursor = connection.cursor()
        cursor.execute("SELECT SYS_CONTEXT('USERENV', 'DB_NAME'), SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') FROM DUAL")
        database, schema = cursor.fetchone()
        return {"version": connection.version, "database": database, "schema": schema}
