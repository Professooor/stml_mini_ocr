import threading
import time

from app.errors import ServiceError

LOCK_SECONDS = 120

_locks = {}
_locks_guard = threading.Lock()


def take_lock(sc_id, username, token):
    with _locks_guard:
        lock = _live_lock(sc_id)
        if lock is not None and lock["token"] != token:
            raise ServiceError(locked_message(lock), 409, "INVOICE_LOCKED")
        now = time.time()
        if lock is None:
            _locks[sc_id] = {"username": username, "token": token, "since": now, "seen": now}
        else:
            lock["seen"] = now


def release_lock(sc_id, token):
    with _locks_guard:
        lock = _locks.get(sc_id)
        if lock is not None and lock["token"] == token:
            del _locks[sc_id]


def locked_by_other(sc_id, token):
    with _locks_guard:
        lock = _live_lock(sc_id)
        if lock is None or lock["token"] == token:
            return None
        return lock["username"]


def locked_message(lock):
    since = time.strftime("%H:%M", time.localtime(lock["since"]))
    return (lock["username"] + " has this invoice open in Validation since " + since +
            ". You can open it when they leave it.")


def _live_lock(sc_id):
    lock = _locks.get(sc_id)
    if lock is None:
        return None
    if time.time() - lock["seen"] > LOCK_SECONDS:
        del _locks[sc_id]
        return None
    return lock
