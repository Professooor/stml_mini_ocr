import logging
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import config
from app.api import health_api, upload_api, document_api, page_image_api, ocr_api, invoice_data_api, frontend_api, document_delete_api, invoice_posting_api
from app.api.error_handlers import register_error_handlers
from app.services import storage_service, ocr_processing_service


def setup_logging():
    """Write the app's messages to logs/app.log (5 files of 5 MB, the oldest is removed) and to the screen."""
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = RotatingFileHandler(config.LOG_DIR / "app.log", maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=[log_file, logging.StreamHandler()])


setup_logging()


@asynccontextmanager
async def lifespan(app):
    """Run setup when the server starts and cleanup when it stops."""
    storage_service.ensure_storage_dirs()
    ocr_processing_service.recover_interrupted_jobs()
    ocr_processing_service.start_worker()
    yield


app = FastAPI(title=config.APP_NAME, lifespan=lifespan)

register_error_handlers(app)
app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")

app.include_router(health_api.router)
app.include_router(upload_api.router)
app.include_router(document_api.router)
app.include_router(page_image_api.router)
app.include_router(ocr_api.router)
app.include_router(invoice_data_api.router)
app.include_router(frontend_api.router)
app.include_router(document_delete_api.router)
app.include_router(invoice_posting_api.router)

if __name__ == "__main__":
    uvicorn.run(app, host=config.HOST, port=config.PORT)
