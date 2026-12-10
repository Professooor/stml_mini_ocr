import logging
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler

import uvicorn
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app import config, current_login
from app.api import health_api, upload_api, document_api, page_image_api, ocr_api, invoice_data_api, frontend_api, document_delete_api, invoice_posting_api, login_api, validation_api
from app.api.document_access import check_document_org
from app.api.error_handlers import register_error_handlers
from app.services import storage_service, ocr_processing_service, login_service


def setup_logging():
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = RotatingFileHandler(config.LOG_DIR / "app.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=[log_file, logging.StreamHandler()])


setup_logging()


@asynccontextmanager
async def lifespan(app):
    storage_service.ensure_storage_dirs()
    ocr_processing_service.recover_interrupted_jobs()
    ocr_processing_service.start_worker()
    yield


app = FastAPI(title=config.APP_NAME, lifespan=lifespan)

register_error_handlers(app)


def is_page(path):
    if path in ("/", "/responsibility", "/logout"):
        return True
    for start in ("/review", "/batch", "/validation", "/matching"):
        if path.startswith(start):
            return True
    return False


@app.middleware("http")
async def require_login(request: Request, call_next):
    root_path = request.scope.get("root_path", "")
    path = request.url.path.removeprefix(root_path)
    if path in ("/login", "/api/health") or path.startswith("/static/"):
        return await call_next(request)

    user = login_service.get_user(request.cookies.get("xxda_session"))
    if user is not None:
        request.state.user = user
        current_login.set_login(user["responsibility"])
        if user["responsibility"] is not None or path in ("/responsibility", "/logout"):
            return await call_next(request)

    if is_page(path):
        return RedirectResponse(root_path + "/login", status_code=303)
    return JSONResponse({"success": False,
                         "error": {"code": "LOGIN_REQUIRED",
                                   "message": "Please log in and select a responsibility."}},
                        status_code=401)


app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")

app.include_router(health_api.router)
app.include_router(upload_api.router)
app.include_router(document_api.router, dependencies=[Depends(check_document_org)])
app.include_router(page_image_api.router, dependencies=[Depends(check_document_org)])
app.include_router(ocr_api.router, dependencies=[Depends(check_document_org)])
app.include_router(invoice_data_api.router, dependencies=[Depends(check_document_org)])
app.include_router(frontend_api.router)
app.include_router(document_delete_api.router, dependencies=[Depends(check_document_org)])
app.include_router(invoice_posting_api.router, dependencies=[Depends(check_document_org)])
app.include_router(login_api.router)
app.include_router(validation_api.router)

if __name__ == "__main__":
    uvicorn.run(app, host=config.HOST, port=config.PORT, loop="asyncio:SelectorEventLoop")
