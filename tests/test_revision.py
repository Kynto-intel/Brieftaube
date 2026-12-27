"""Hermes loads the page's code again only if a Python file in dashboard/ changed."""

import importlib.util
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def script(root):
    spec = importlib.util.spec_from_file_location("sync_revision", ROOT / "scripts" / "sync_revision.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT, module.TARGET = root, root / "dashboard" / "revision.py"
    return module


def test_revision_is_up_to_date():
    assert script(ROOT).main(["--check"]) == 0, "run: python scripts/sync_revision.py"


def test_a_change_outside_of_dashboard_changes_a_file_in_it(tmp_path):
    (tmp_path / "dashboard").mkdir()
    shutil.copy(ROOT / "cases.py", tmp_path)
    sync = script(tmp_path)
    assert sync.main([]) == 0 and sync.main(["--check"]) == 0
    before = sync.TARGET.read_bytes()
    text = (tmp_path / "cases.py").read_bytes().replace(b"\r\n", b"\n")
    (tmp_path / "cases.py").write_bytes(text.replace(b"\n", b"\r\n"))
    assert sync.main(["--check"]) == 0  # Windows line endings are no change
    (tmp_path / "cases.py").write_bytes(text + b"\n# changed\n")
    assert sync.main(["--check"]) == 1
    sync.main([])
    assert sync.TARGET.read_bytes() != before
