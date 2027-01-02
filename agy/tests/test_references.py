"""The same tests as tests/<this file name> at the repository root, run against this edition (one text, not three)."""
from pathlib import Path

_ROOT_TESTS = Path(__file__).resolve().parents[2] / "tests"
_ISOLATE, _SHARED = _ROOT_TESTS / "edition_isolation.py", _ROOT_TESTS / Path(__file__).name
exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # noqa: S102 (our own file)
exec(compile(_SHARED.read_bytes(), str(_SHARED), "exec"))  # noqa: S102 (our own file)
