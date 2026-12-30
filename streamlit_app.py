"""Single-process entry point for hosted demos (Streamlit Community Cloud, Hugging Face Spaces).

Starts the FastAPI backend in a background thread on 127.0.0.1:8000, and again when its code changes,
then runs the normal dashboard in frontend/app.py. Locally you can still use run_local.sh.
"""
import hashlib
import os
import runpy
import socket
import sys
import threading
import time

import streamlit as st

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def _api_up() -> bool:
    s = socket.socket()
    s.settimeout(0.5)
    try:
        s.connect(("127.0.0.1", 8000))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _code_version(part: str) -> str:
    """Changes when a file of this part changes. A hosted app gets new files after a push, but its process keeps running."""
    files = [os.path.join(folder, f) for folder, _, names in os.walk(os.path.join(ROOT, part)) for f in names if f.endswith(".py")]
    return hashlib.sha256("".join(f"{f}{os.stat(f).st_mtime_ns}" for f in sorted(files)).encode()).hexdigest()


def _forget(part: str) -> None:
    for name in [m for m in sys.modules if m == part or m.startswith(part + ".")]:
        sys.modules.pop(name, None)


@st.cache_resource(show_spinner=False)
def _running() -> dict:
    """The API server of this process, kept between page loads."""
    return {"lock": threading.Lock(), "server": None, "thread": None, "version": "", "screens": ""}


def _start_api() -> bool:
    state, version, screens = _running(), _code_version("backend"), _code_version("frontend")
    with state["lock"]:
        if state["screens"] != screens:
            _forget("frontend")
            state["screens"] = screens
        if state["server"] is None and _api_up():
            return True  # somebody else started it, for example run_local.sh
        if state["server"] is not None and state["version"] == version and _api_up():
            return True
        if state["server"] is not None:  # new code: stop the old API and forget its modules, so the screen and the API match
            state["server"].should_exit = True
            state["thread"].join(timeout=20)
            _forget("backend")
        if not (os.path.exists(os.path.join(ROOT, "data", "samples", "invoices_open.json"))):
            runpy.run_path(os.path.join(ROOT, "scripts", "generate_samples.py"), run_name="__main__")
        import uvicorn

        server = uvicorn.Server(uvicorn.Config("backend.main:app", host="127.0.0.1", port=8000, log_level="warning", timeout_graceful_shutdown=5))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        state.update(server=server, thread=thread, version=version)
        for _ in range(240):  # allow up to 2 minutes
            if _api_up():
                return True
            time.sleep(0.5)
        return False


_start_api()
runpy.run_path(os.path.join(ROOT, "frontend", "app.py"), run_name="__main__")
