"""Web UI import smoke test (no browser/server).

Input: src/web/app.py module. Output: import and handler presence assertions.
Run: .venv/bin/python -m pytest test/test_web_smoke.py -q
"""

import importlib.util
from pathlib import Path


def _load_web_app():
    path = Path(__file__).resolve().parent.parent / "src" / "web" / "app.py"
    spec = importlib.util.spec_from_file_location("talent_web_app", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_web_app_imports_without_running_main():
    module = _load_web_app()
    assert hasattr(module, "main")
    assert hasattr(module, "_handle_result")
    assert hasattr(module, "_resume")
