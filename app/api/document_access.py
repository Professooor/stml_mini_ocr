from fastapi import Request

from app.services import document_metadata_service


def check_document_org(request: Request):
    document_id = request.path_params.get("document_id")
    if document_id is not None:
        document_metadata_service.read_my_metadata(document_id)
