import shutil
import uuid
import json
import threading
import time

from app import config
from app.errors import ServiceError

HEX_CHARACTERS = "0123456789abcdef"


def documents_root():
    """Folder that holds one sub-folder per document."""
    return config.STORAGE_DIR / "documents"

_sequence_lock = threading.Lock()


def next_sequence_number():
    """Return the next number from storage/sequence.txt (1, 2, 3, ...) and remember it."""
    path = config.STORAGE_DIR / "sequence.txt"
    with _sequence_lock:
        text = path.read_text(encoding="utf-8").strip() if path.exists() else ""
        number = (int(text) if text.isdigit() else 0) + 1
        path.write_text(str(number), encoding="utf-8")
        return number


def new_document_id():
    """Make a new random 16-character id."""
    return uuid.uuid4().hex[:16]


def is_document_id(text):
    """True for an id such as '3b9704595b5640f4': no '/', '..' or other characters that could leave the folder."""
    if len(text) != 16:
        return False
    for character in text:
        if character not in HEX_CHARACTERS:
            return False
    return True


def get_document_dir(document_id):
    """Return the folder of one document, after checking the id is safe (16 characters 0-9 / a-f only)."""
    if not is_document_id(document_id or ""):
        raise ServiceError(
            "Invalid document id.",
            status_code=400,
            code="INVALID_DOCUMENT_ID",
        )
    return documents_root() / document_id


def ensure_storage_dirs():
    """Create the storage folders if they do not exist yet."""
    config.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    (documents_root()).mkdir(parents=True, exist_ok=True)


def write_json(path, data):
    """Save a dict as JSON safely: write a temp file, then swap it in at once."""
    temp_path = path.with_name(path.name + ".tmp")
    temp_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    # On Windows the swap is refused ("Access is denied") while someone else has the file open for a
    # moment, e.g. the browser asking for OCR progress or the antivirus scanning it. Wait a little and try again.
    for attempt in range(10):
        try:
            temp_path.replace(path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.1)


def read_json(path):
    """Load a JSON file back into a Python dict."""
    return json.loads(path.read_text(encoding="utf-8"))


def remove_path(path):
    """Delete a document folder, but never anything outside storage/documents."""
    root = documents_root().resolve()
    target = path.resolve()
    if target == root or not target.is_relative_to(root):
        raise RuntimeError(f"Refusing to delete a path outside storage: {target}")
    shutil.rmtree(target)

