from fastapi import APIRouter
from app.api_responses import success
from app.services import health_service

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health():
    return success(data=health_service.get_health(), message="Service is healthy")
