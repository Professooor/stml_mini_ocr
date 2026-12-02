import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config
from app.errors import ServiceError
from app.services import oracle_db_service

print(f"ORACLE_ENABLED : {config.ORACLE_ENABLED}")
print(f"ORACLE_DSN     : {config.ORACLE_DSN or '(not set)'}")
print(f"ORACLE_USER    : {config.ORACLE_USER or '(not set)'}")
print(f"ORACLE_PASSWORD: {'(set)' if config.ORACLE_PASSWORD else '(not set)'}")
print(f"Mode           : {'thick (' + config.ORACLE_CLIENT_LIB_DIR + ')' if config.ORACLE_CLIENT_LIB_DIR else 'thin'}")

try:
    info = oracle_db_service.check_connection()
except ServiceError as error:
    print(f"FAILED: {error.message} (details are in the messages above)")
    sys.exit(1)

print(f"Connected. Database {info['database']}, schema {info['schema']}, version {info['version']}")
