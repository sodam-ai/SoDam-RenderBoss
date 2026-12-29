"""Run by every Codex and Antigravity test file before it loads anything of its edition.

The repository root has modules of the same names, so one that was loaded first, or a root folder on the search path,
would give an edition test the root's code. Both are removed here, once, for every test file:

    exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # __file__ is the test file that runs this

tests/test_edition_paths.py loads this file by its own path to judge with the same other_edition().
"""

from pathlib import Path


def other_edition(path: str, edition: Path) -> bool:
    """Is this code of this repository (a file or a folder of it) that is not the edition's own?

    Only the folders that hold its code count. Anything else in the repository, such as a .venv with the installed
    packages (README, chapter 14), is nobody's code.
    """
    found, repository = Path(path).resolve(), edition.parent
    if not found.is_relative_to(repository):
        return False
    parts = found.relative_to(repository).parts
    owner = "root"
    if parts[:1] in (("codex",), ("agy",), ("claude",)):
        owner, parts = parts[0], parts[1:]
    code = not parts or parts[0] in ("scripts", "tests", "plugins") or len(parts) == 1 and parts[0].endswith(".py")
    return code and owner != edition.name


def _isolate(test_file: str) -> None:
    import sys

    edition = Path(test_file).resolve().parents[1]

    # 1) forget modules of the same repository that are not this edition's (a namespace package has only folders)
    forget = set()
    for name, module in list(sys.modules.items()):
        values = getattr(module, "__dict__", {})
        file = values.get("__file__")
        places = [file] if file else list(values.get("__path__", []))
        if name not in ("__main__", "__mp_main__") and any(other_edition(place, edition) for place in places):
            parts = name.split(".")
            # and its packages: `from scripts import x` takes the x that the package still holds, before searching
            forget.update(".".join(parts[:end]) for end in range(1, len(parts) + 1))
    for name in forget:
        sys.modules.pop(name, None)

    # 2) search this edition first, and never the others
    scripts = edition / "scripts"
    if not scripts.is_dir():
        scripts = edition / "plugins" / "sodam-renderboss" / "scripts"
    own = [str(scripts), str(edition / "tests"), str(edition)]
    sys.path[:] = own + [entry for entry in sys.path if entry not in own and not other_edition(entry, edition)]


if not __file__.endswith("edition_isolation.py"):  # run by a test file; a load of this file only takes the rule
    _isolate(__file__)
    del _isolate, other_edition
