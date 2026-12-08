from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app import config
from app.api.frontend_api import render_page
from app.errors import ServiceError
from app.services import login_service

router = APIRouter(include_in_schema=False)


def redirect(request, path):
    return RedirectResponse(request.scope.get("root_path", "") + path, status_code=303)


def show_login_page(request, user=None, error=""):
    responsibilities = []
    if user is not None:
        try:
            responsibilities = login_service.get_responsibilities(user)
        except ServiceError as service_error:
            error = service_error.message
    return render_page(
        request,
        "login.html",
        {"user": user, "responsibilities": responsibilities, "error": error},
    )


@router.get("/login")
def login_page(request: Request):
    user = login_service.get_user(request.cookies.get("xxda_session"))
    return show_login_page(request, user)


@router.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...)):
    try:
        token = login_service.login(username, password)
    except ServiceError as error:
        return show_login_page(request, error=error.message)

    login_service.logout(request.cookies.get("xxda_session"))
    response = redirect(request, "/login")
    response.set_cookie(
        "xxda_session",
        token,
        max_age=login_service.SESSION_SECONDS,
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SECURE,
    )
    return response


@router.post("/responsibility")
def choose_responsibility(
    request: Request, choice: str = Form(...), match_type: str = Form(...)
):
    try:
        login_service.select_responsibility(request.state.user, choice, match_type)
    except ServiceError as error:
        return show_login_page(request, request.state.user, error.message)
    return redirect(request, "/")


def page_after_switch(request):
    """Stay on the Validation or Review list. An invoice page goes back to its list: the invoice may be of the other type."""
    referer = request.headers.get("referer", "")
    for path in ("/validation", "/review"):
        if path in referer:
            return path
    return "/"


@router.post("/match-type")
def change_match_type(request: Request, match_type: str = Form(...)):
    try:
        login_service.change_match_type(request.state.user, match_type)
    except ServiceError as error:
        return show_login_page(request, request.state.user, error.message)
    return redirect(request, page_after_switch(request))


@router.post("/logout")
def logout(request: Request):
    login_service.logout(request.cookies.get("xxda_session"))
    response = redirect(request, "/login")
    response.delete_cookie("xxda_session")
    return response
