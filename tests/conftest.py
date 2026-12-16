# SPDX-License-Identifier: Apache-2.0
import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


@pytest.fixture
def root():
    return ROOT


@pytest.fixture
def sample_upload():
    with (ROOT / "examples" / "sample-upload.json").open(encoding="utf-8") as f:
        return copy.deepcopy(json.load(f))


@pytest.fixture
def write_json(tmp_path):
    def _write(obj, name="upload.json"):
        path = tmp_path / name
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
    return _write


@pytest.fixture(autouse=True)
def _utf8_child_output(monkeypatch):
    """Child processes print UTF-8 so tests read the same output on every OS,
    and fail on file I/O that relies on the platform's default encoding."""
    monkeypatch.setenv("PYTHONIOENCODING", "utf-8")
    monkeypatch.setenv("PYTHONWARNDEFAULTENCODING", "1")
    monkeypatch.setenv("PYTHONWARNINGS", "error::EncodingWarning")
