import shutil
import uuid
import json
import time

from app import config
from app.errors import ServiceError

HEX_CHARACTERS = "0123456789abcdef"


def documents_root():
    return config.STORAGE_DIR / "documents"


def new_document_id():
    return uuid.uuid4().hex[:16]


def is_document_id(text):
    if len(text) != 16:
        return False
    for character in text:
        if character not in HEX_CHARACTERS:
            return False
    return True


def get_document_dir(document_id):
    if not is_document_id(document_id or ""):
        raise ServiceError(
            "Invalid document id.",
            status_code=400,
            code="INVALID_DOCUMENT_ID",
        )
    return documents_root() / document_id


def ensure_storage_dirs():
    config.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    documents_root().mkdir(parents=True, exist_ok=True)


def write_json(path, data):
    temp_path = path.with_name(path.name + ".tmp")
    temp_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    move_file(temp_path, path)


def move_file(source, target):
    for attempt in range(10):
        try:
            source.replace(target)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.1)


def delete_file(path):
    for attempt in range(10):
        try:
            path.unlink(missing_ok=True)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.1)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def remove_path(path):
    root = documents_root().resolve()
    target = path.resolve()
    if target == root or not target.is_relative_to(root):
        raise RuntimeError(f"Refusing to delete a path outside storage: {target}")
    shutil.rmtree(target)
