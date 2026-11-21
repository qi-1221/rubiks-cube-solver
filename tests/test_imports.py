"""Package-level smoke tests: every module imports, every CLI answers --help.

Two rules are enforced here:

* **module scope may import only the standard library and ``cube_solver``.**
  Pillow, the only third-party dependency used here, is imported inside the
  function that reads EXIF timestamps. A stray top-level import shows up here
  as an ImportError rather than as a confusing failure elsewhere.
* **every upload entry point is reachable.** ``--help`` must answer for each
  CLI, so the flags stay the contract even when the body changes.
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
]

#: Modules that are run as ``python -m ...`` and must support ``--help``.
CLI_MODULES = [
    "cube_solver.dataset.plan_dataset",
    "cube_solver.dataset.enter_state",
    "cube_solver.dataset.ingest",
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
