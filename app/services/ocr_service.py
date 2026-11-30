import os
import threading
import time

from PIL import Image

from app import config
from app.errors import ServiceError
from app.services import document_metadata_service, storage_service

_engine = None
_engine_lock = threading.Lock()


def get_engine():
    global _engine
    with _engine_lock:
        if _engine is None:
            os.environ["PADDLE_PDX_CACHE_HOME"] = str(config.OCR_MODEL_DIR / "paddlex_cache")
            os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"
            from paddleocr import PaddleOCR

            _engine = PaddleOCR(
                text_detection_model_name=config.OCR_DET_MODEL,
                text_recognition_model_name=config.OCR_REC_MODEL,
                text_detection_model_dir=str(config.OCR_MODEL_DIR / f"{config.OCR_DET_MODEL}_onnx"),
                text_recognition_model_dir=str(config.OCR_MODEL_DIR / f"{config.OCR_REC_MODEL}_onnx"),
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
                device="cpu",
                engine="onnxruntime",
            )
        return _engine


def read_image(image_path):
    lines = []
    for result in get_engine().predict(str(image_path)):
        data = result.json["res"]
        for text, score, box in zip(data["rec_texts"], data["rec_scores"], data["rec_boxes"]):
            lines.append({"text": text, "score": round(score, 4), "box": box})
    return lines


def read_page(image_path):
    lines = read_image(image_path)
    if not is_sideways(lines):
        return lines

    best_lines, best_picture = None, None
    turned_path = image_path.with_name(image_path.stem + "_turned.png")
    for angle in (90, 270):
        with Image.open(image_path) as picture:
            turned = picture.rotate(angle, expand=True)
        turned.save(turned_path)
        turned_lines = read_image(turned_path)
        turned_path.unlink()
        if best_lines is None or average_score(turned_lines) > average_score(best_lines):
            best_lines, best_picture = turned_lines, turned
    best_picture.save(image_path)
    return best_lines


def is_sideways(lines):
    standing = 0
    counted = 0
    for line in lines:
        if len(line["text"]) <= 3:
            continue
        x1, y1, x2, y2 = line["box"]
        counted += 1
        if y2 - y1 > x2 - x1:
            standing += 1
    return counted > 0 and standing * 2 > counted


def average_score(lines):
    if not lines:
        return 0
    total = 0
    for line in lines:
        total += line["score"]
    return total / len(lines)


def ocr_result_path(document_id, page_number):
    return storage_service.get_document_dir(document_id) / "ocr" / f"page_{page_number:04d}.json"


def ocr_document(document_id):
    metadata = document_metadata_service.read_metadata(document_id)
    page_count = metadata.get("page_count") or 0
    if page_count == 0:
        raise ServiceError("Convert the document to images first.", 409, "NOT_CONVERTED")

    document_dir = storage_service.get_document_dir(document_id)
    (document_dir / "ocr").mkdir(exist_ok=True)

    for page_number in range(1, page_count + 1):
        if ocr_result_path(document_id, page_number).exists():
            continue
        image_path = document_dir / "pages" / f"page_{page_number:04d}.png"
        started = time.time()

        lines = read_page(image_path)

        storage_service.write_json(ocr_result_path(document_id, page_number), {
            "page": page_number,
            "dpi": metadata["dpi"],
            "seconds": round(time.time() - started, 1),
            "lines": lines,
        })

    return document_metadata_service.update_metadata(document_id, {"ocr_status": "done"})


def get_page_result(document_id, page_number):
    path = ocr_result_path(document_id, page_number)
    if not path.exists():
        raise ServiceError("No OCR result for this page yet.", 404, "OCR_RESULT_NOT_FOUND")
    return storage_service.read_json(path)
