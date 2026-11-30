from contextvars import ContextVar

_responsibility = ContextVar("responsibility", default=None)


def set_login(responsibility):
    _responsibility.set(responsibility)


def login_value(name):
    return _responsibility.get()[name]
