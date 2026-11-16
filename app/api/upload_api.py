from fastapi import APIRouter, File, UploadFile

from app.api_responses import success
from app.services import upload_service

router = APIRouter(prefix="/api", tags=["upload"])


@router.post("/upload")
async def upload(file: UploadFile = File(...)):
    """Receive one document from the browser."""
    content = await file.read()
    data = upload_service.save_upload(file.filename, content)
    return success(data=data, message="File uploaded")
