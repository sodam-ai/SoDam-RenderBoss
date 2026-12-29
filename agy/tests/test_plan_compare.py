"""The plan_compare tests are one file, tests/test_plan_compare.py at the repository root; here it runs on this edition's script."""
from pathlib import Path

_ISOLATE = Path(__file__).resolve().parents[2] / "tests" / "edition_isolation.py"
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)

_source = Path(__file__).resolve().parents[2] / "tests" / "test_plan_compare.py"
exec(compile(_source.read_text(encoding="utf-8"), str(_source), "exec"))  # noqa: S102 - a fixed file of this repository, no input reaches it
