"""Package-level smoke tests: every module imports, every CLI answers --help.

Two rules are enforced here, and both exist to keep the dataset work runnable
while it is half finished:

* **module scope may import only the standard library and ``cube_solver``.**
  Pillow, OpenCV and NumPy are imported inside function bodies, so
  ``uv run pytest`` works after a plain ``uv sync`` with no optional extras.
  A stray top-level ``import cv2`` shows up here as an ImportError rather than
  as a confusing failure in an unrelated test.
* **every entry point is reachable.** ``--help`` must work before the body is
  implemented, so the flags are the design and not an afterthought.
"""

import importlib
import pkgutil

import pytest

import cube_solver
from cube_solver import dataset as dataset_package

#: Modules that must import with no optional dependencies installed.
LIBRARY_MODULES = [
    "cube_solver.config",
    "cube_solver.cube",
    "cube_solver.dataio",
    "cube_solver.terminal_net",
]

#: Modules that are run as ``python -m ...`` and must support ``--help``.
CLI_MODULES = [
    "cube_solver.dataset.plan_dataset",
    "cube_solver.dataset.enter_state",
    "cube_solver.dataset.ingest",
    "cube_solver.dataset.check_dataset",
    "cube_solver.dataset.render_state",
    "cube_solver.dataset.extract_patches",
]


def discover_modules() -> list[str]:
    """Every importable module under ``cube_solver``, found by walking the package."""
    names = ["cube_solver", "cube_solver.dataset"]
    for info in pkgutil.walk_packages(cube_solver.__path__, prefix="cube_solver."):
        names.append(info.name)
    return names


@pytest.mark.parametrize("name", discover_modules())
def test_every_module_imports_without_optional_dependencies(name):
    importlib.import_module(name)


@pytest.mark.parametrize("name", LIBRARY_MODULES)
def test_library_modules_are_importable_by_name(name):
    assert importlib.import_module(name) is not None


@pytest.mark.parametrize("name", CLI_MODULES)
def test_cli_modules_expose_parse_args_and_main(name):
    module = importlib.import_module(name)
    assert callable(module.parse_args)
    assert callable(module.main)


@pytest.mark.parametrize("name", CLI_MODULES)
def test_cli_help_exits_zero_and_prints_usage(name, capsys):
    module = importlib.import_module(name)
    with pytest.raises(SystemExit) as exit_info:
        module.main(["--help"])
    assert exit_info.value.code == 0
    assert "usage:" in capsys.readouterr().out


def test_the_dataset_package_documents_how_to_run_its_modules():
    """The docstring is the only place the ``python -m`` convention is written down."""
    assert dataset_package.__doc__ is not None
    assert "python -m cube_solver.dataset" in dataset_package.__doc__
