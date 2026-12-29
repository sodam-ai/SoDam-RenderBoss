"""Run by every Codex and Antigravity test file before it loads anything of its edition.

The repository root has modules of the same names, so one that was loaded first, or a root folder on the search path,
would give an edition test the root's code. Both are removed here, once, for every test file:

    exec(compile(_ISOLATE.read_bytes(), str(_ISOLATE), "exec"))  # __file__ is the test file that runs this
"""


def _isolate(test_file: str) -> None:
    import sys
    from pathlib import Path

    edition = Path(test_file).resolve().parents[1]
    repository = edition.parent

    def other_edition(path: str) -> bool:
        found = Path(path).resolve()
        return found.is_relative_to(repository) and not found.is_relative_to(edition) \
            and "site-packages" not in found.parts

    # 1) forget modules of the same repository that are not this edition's (a namespace package has only folders)
    forget = set()
    for name, module in list(sys.modules.items()):
        values = getattr(module, "__dict__", {})
        file = values.get("__file__")
        places = [file] if file else list(values.get("__path__", []))
        if name not in ("__main__", "__mp_main__") and any(other_edition(place) for place in places):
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
    sys.path[:] = own + [entry for entry in sys.path if entry not in own and not other_edition(entry)]


_isolate(__file__)
del _isolate
