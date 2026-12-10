from importlib.metadata import PackageNotFoundError, version

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app import config

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=str(config.TEMPLATES_DIR))


def ocr_engine_label():
    try:
        paddle = f"PaddleOCR {version('paddleocr')}"
    except PackageNotFoundError:
        paddle = "PaddleOCR"
    model = config.OCR_DET_MODEL.removesuffix("_det").replace("_", " ")
    return f"{paddle} · onnxruntime · {model}"


def static_version():
    newest = 0
    for folder in ("css", "js"):
        for path in (config.STATIC_DIR / folder).iterdir():
            newest = max(newest, int(path.stat().st_mtime))
    return str(newest)


def redirect(request, path):
    return RedirectResponse(request.scope.get("root_path", "") + path, status_code=303)


def render_page(request, template_name, context=None):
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
    return render_page(request, "upload.html", {
        "max_upload_mb": config.MAX_UPLOAD_MB,
        "dpi_min": config.MIN_DPI,
        "dpi_max": config.MAX_DPI,
        "dpi_default": config.DEFAULT_DPI,
        "allowed_extensions": sorted(config.ALLOWED_EXTENSIONS),
    })


@router.get("/review")
def review_list_page(request: Request):
    return render_page(request, "review.html", {"document_id": ""})


@router.get("/review/{document_id}")
def review_document_page(request: Request, document_id: str):
    return render_page(request, "review.html", {"document_id": document_id})


@router.get("/batch/{document_id}")
def batch_page(request: Request, document_id: str):
    return render_page(request, "batch.html", {"document_id": document_id})


@router.get("/validation")
def validation_list_page(request: Request):
    return render_page(request, "validation.html", {"invoice_id": ""})


@router.get("/validation/{invoice_id}")
def validation_invoice_page(request: Request, invoice_id: int):
    return render_page(request, "validation.html", {"invoice_id": invoice_id})


@router.get("/matching")
def old_matching_list_page(request: Request):
    return redirect(request, "/validation")


@router.get("/matching/{invoice_id}")
def old_matching_invoice_page(request: Request, invoice_id: int):
    return redirect(request, "/validation/" + str(invoice_id))


@router.get("/review/{document_id}/invoices")
def old_batch_page(request: Request, document_id: str):
    return redirect(request, "/batch/" + document_id)
