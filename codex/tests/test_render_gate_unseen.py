"""The same tests as tests/<this file name> at the repository root, run against this edition (one text, not three)."""
from pathlib import Path

_SHARED = Path(__file__).resolve().parents[2] / "tests" / Path(__file__).name
exec(compile(_SHARED.read_bytes(), str(_SHARED), "exec"))  # noqa: S102 (our own file)
