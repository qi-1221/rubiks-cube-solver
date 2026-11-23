"""Scripts for recording and uploading the photo dataset.

Run every entry point as a module so imports resolve without path hacks::

    uv run python -m cube_solver.dataset.plan_dataset
    uv run python -m cube_solver.dataset.enter_state s007
    uv run python -m cube_solver.dataset.ingest 2026-11-16-a --dry-run

Each module owns one step of the pipeline and exports plain functions that the
tests can call without ``argparse``. ``main(argv)`` parses arguments and returns
an exit code. The ``__main__`` guard calls ``sys.exit``.
"""
