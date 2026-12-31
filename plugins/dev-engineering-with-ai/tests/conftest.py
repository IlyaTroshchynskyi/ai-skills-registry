import json
import shutil
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.dont_write_bytecode = True

from helpers import Workspace, build_workspace  # noqa: E402


@pytest.fixture(scope="session")
def pristine_workspace(tmp_path_factory: pytest.TempPathFactory) -> Workspace:
    return build_workspace(tmp_path_factory.mktemp("pristine"))


@pytest.fixture
def workspace(tmp_path: Path, pristine_workspace: Workspace) -> Workspace:
    for name in ("project", "home", "bin"):
        shutil.copytree(pristine_workspace.folder / name, tmp_path / name)
    return replace(pristine_workspace, folder=tmp_path, answers=json.loads(json.dumps(pristine_workspace.answers)))
