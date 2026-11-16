import platform
from datetime import datetime

from app import config
from app.services import oracle_db_service


def get_health():
    """Return basic facts about the running server."""
    return {
        "status": "ok",
        "app": config.APP_NAME,
        "python": platform.python_version(),
        "time": datetime.now().isoformat(timespec="seconds"),
        "storage_dir": str(config.STORAGE_DIR),
        "oracle": {"enabled": config.ORACLE_ENABLED, "configured": oracle_db_service.is_configured()},
    }
