import logging
import queue
import threading

from app.errors import ServiceError
from app.services import label_learning_service, document_metadata_service, ocr_service, storage_service

logger = logging.getLogger(__name__)

_ocr_queue = queue.Queue()


def queue_ocr(document_id):
    metadata = document_metadata_service.read_metadata(document_id)
    if not metadata.get("page_count"):
        raise ServiceError(
            "Convert the document to images first.", 409, "NOT_CONVERTED"
        )
    if metadata.get("ocr_status") in ("queued", "running"):
        raise ServiceError("OCR is already queued or running.", 409, "OCR_IN_PROGRESS")

    data = document_metadata_service.update_metadata(
        document_id, {"ocr_status": "queued"}
    )
    _ocr_queue.put(document_id)
    return data


def _worker_loop():
    while True:
        document_id = _ocr_queue.get()
        try:
            document_metadata_service.update_metadata(
                document_id, {"ocr_status": "running"}
            )

            ocr_service.ocr_document(document_id)
            learn_new_labels(document_id)
        except Exception:
            logger.exception("OCR failed for document %s", document_id)
            document_metadata_service.update_metadata(
                document_id, {"ocr_status": "failed"}
            )
        finally:
            _ocr_queue.task_done()


def learn_new_labels(document_id):
    try:
        page_count = document_metadata_service.read_metadata(document_id).get("page_count") or 0
        for page_number in range(1, page_count + 1):
            lines = ocr_service.get_page_result(document_id, page_number)["lines"]
            for added in label_learning_service.learn_labels(lines):
                logger.info("New label '%s' for %s learned from document %s",
                            added["label"], added["field"], document_id)
    except Exception:
        logger.exception("Could not learn labels from document %s", document_id)


def start_worker():
    thread = threading.Thread(target=_worker_loop, daemon=True, name="ocr-worker")
    thread.start()


def get_ocr_progress(document_id):
    metadata = document_metadata_service.read_metadata(document_id)
    ocr_dir = storage_service.get_document_dir(document_id) / "ocr"
    pages_done = len(list(ocr_dir.glob("page_*.json"))) if ocr_dir.exists() else 0
    return {
        "ocr_status": metadata.get("ocr_status"),
        "page_count": metadata.get("page_count") or 0,
        "pages_done": pages_done,
    }


def recover_interrupted_jobs():
    for document_dir in storage_service.documents_root().iterdir():
        metadata_path = document_dir / "document.json"
        if not metadata_path.exists():
            continue
        metadata = storage_service.read_json(metadata_path)
        if metadata.get("ocr_status") in ("queued", "running"):
            document_metadata_service.update_metadata(
                metadata["document_id"], {"ocr_status": "failed"}
            )
            logger.warning(
                "OCR of document %s was interrupted", metadata["document_id"]
            )
