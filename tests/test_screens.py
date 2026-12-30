"""Opens the real app with Streamlit's own test tool, and follows the owner from Today to a decision."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

testing = pytest.importorskip("streamlit.testing.v1")
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    """The API in its own process with an empty database, so other tests are not touched."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{(tmp_path_factory.mktemp('db') / 'screens.db').as_posix()}", "LLM_PROVIDER": "offline", "MICROFLOW_ENV": "local",
           "MICROFLOW_SKIP_DOTENV": "1", "MICROFLOW_SEED_DEMO": "1", "REDIS_URL": ""}
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app", "--port", str(port), "--log-level", "error"], cwd=ROOT, env=env)
    for _ in range(240):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.25)
    old = os.environ.get("MICROFLOW_API")
    os.environ["MICROFLOW_API"] = f"http://127.0.0.1:{port}"
    yield
    process.terminate()
    process.wait(timeout=20)
    os.environ.pop("MICROFLOW_API")
    if old:
        os.environ["MICROFLOW_API"] = old


def page_text(app) -> str:
    return " ".join(m.value for m in app.markdown)


def click(app, key: str):
    app.button(key=key).click()
    app.run()
    assert not app.exception and not app.error, (app.exception, app.error)
    return app


def test_owner_goes_from_today_to_a_decision(api):
    app = testing.AppTest.from_file(str(ROOT / "frontend" / "app.py"), default_timeout=120).run()
    assert not app.exception
    next(b for b in app.button if b.label == "Sign in").click()
    app.run()
    assert not app.exception and "لسه مفيش بيانات" in page_text(app)
    click(app, "load_demo")
    assert "الكاش مش هيكفي الأسبوع ده" in page_text(app) and "75,607" in page_text(app) and "18 أكتوبر 2026" in page_text(app)
    click(app, "prepare")
    assert app.session_state["page"] == "approvals" and "قرارات مستنياك: 6" in page_text(app)
    first = next(b.key for b in app.button if b.key and b.key.startswith("m") and b.key.endswith("_0"))
    click(app, first)
    assert "قرارات مستنياك: 5" in page_text(app)
    app.radio(key="language").set_value("English")
    app.run()
    assert not app.exception and "Decisions waiting for you: 5" in page_text(app)
    for page in ("today", "plan", "assistant", "more"):
        app.radio(key="page").set_value(page)
        app.run()
        assert not app.exception and not app.error, page
    for page in ("forecast", "score", "security", "cloud"):
        app.radio(key="more_page").set_value(page)
        app.run()
        assert not app.exception and not app.error, page
