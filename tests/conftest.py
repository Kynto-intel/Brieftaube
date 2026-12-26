"""Load the plugin folder as the package ``brieftaube`` (whatever the folder is called) and keep
every test away from the real profile: settings, .env and data folder are replaced."""

import importlib
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load_package():
    if "brieftaube" in sys.modules:
        return sys.modules["brieftaube"]
    spec = importlib.util.spec_from_file_location(
        "brieftaube", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["brieftaube"] = module
    spec.loader.exec_module(module)
    return module


_load_package()


@pytest.fixture(autouse=True)
def isolated_runtime(tmp_path, monkeypatch):
    """No test reads the real .env, config.yaml or plugin-data folder."""
    runtime = importlib.import_module("brieftaube.runtime")
    env: dict[str, str] = {}
    settings: dict = {}
    monkeypatch.setattr(runtime, "env_value", lambda key: env.get(key, ""))
    monkeypatch.setattr(runtime, "save_env", lambda key, value: env.__setitem__(key, value))
    monkeypatch.setattr(runtime, "settings", lambda: settings)

    def setting(key, default=None):
        node = settings
        for part in key.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    monkeypatch.setattr(runtime, "setting", setting)
    data = tmp_path / "plugin-data"
    data.mkdir()
    monkeypatch.setattr(runtime, "data_dir", lambda: data)
    return {"env": env, "settings": settings, "data": data}
