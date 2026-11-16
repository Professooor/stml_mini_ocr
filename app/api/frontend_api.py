"""HTML pages that people open in the browser."""
from importlib.metadata import PackageNotFoundError, version

from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

from app import config

router = APIRouter(include_in_schema=False)   # pages are not listed in /docs
templates = Jinja2Templates(directory=str(config.TEMPLATES_DIR))


def ocr_engine_label():
    """Footer text such as "PaddleOCR 3.7.0 · onnxruntime · PP-OCRv6 small"."""
    try:
        paddle = f"PaddleOCR {version('paddleocr')}"
    except PackageNotFoundError:
        paddle = "PaddleOCR"
    model = config.OCR_DET_MODEL.removesuffix("_det").replace("_", " ")   # PP-OCRv6_small_det -> PP-OCRv6 small
    return f"{paddle} · onnxruntime · {model}"


def static_version():
    """The time the newest CSS / JS file was changed, e.g. "1794852145".

    The pages load "review.js?v=<this>", so after a file changes the browser downloads it again
    instead of running the old copy from its cache.
    """
    newest = 0
    for folder in ("css", "js"):
        for path in (config.STATIC_DIR / folder).iterdir():
            newest = max(newest, int(path.stat().st_mtime))
    return str(newest)


def render_page(request, template_name, context=None):
    """Render a page with the values every page needs. All of them come from this project's config."""
    page_context = {
        "app_name": config.APP_NAME,
        "app_version": getattr(config, "APP_VERSION", ""),
        "static_version": static_version(),
        "root_path": request.scope.get("root_path", ""),
        "ocr_engine_label": ocr_engine_label(),
    }
    page_context.update(context or {})
    return templates.TemplateResponse(request, template_name, page_context)


@router.get("/")
def upload_page(request: Request):
    """Show the Import page."""
    return render_page(request, "upload.html", {
        "max_upload_mb": config.MAX_UPLOAD_MB,
        "dpi_min": config.MIN_DPI,
        "dpi_max": config.MAX_DPI,
        "dpi_default": config.DEFAULT_DPI,
        # Only PDFs can be converted to page images in this project.
        "allowed_extensions": [".pdf"],
    })


@router.get("/review")
def review_list_page(request: Request):
    """Show the Review Queue (the document list)."""
    return render_page(request, "review.html", {"document_id": ""})


@router.get("/review/{document_id}")
def review_document_page(request: Request, document_id: str):
    """Show the Review page of one document. review.js loads the data through the API."""
    return render_page(request, "review.html", {"document_id": document_id})
