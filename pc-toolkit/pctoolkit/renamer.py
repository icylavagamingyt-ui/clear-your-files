"""Plan and apply bulk renames without overwriting anything."""
import os, uuid
from . import analyzer, cleaner

RESERVED = {"con", "prn", "aux", "nul"} | {f"{p}{i}" for p in ("com", "lpt") for i in range(1, 10)}

def plan(folder, find="", replace="", prefix="", suffix="", number=False):
    """Return [(old_name, new_name)] for files that would change."""
    folder = analyzer.check_root(folder)
    names = os.listdir(folder)
    files = sorted((n for n in names
                    if os.path.isfile(os.path.join(folder, n))
                    and not cleaner.is_link(os.lstat(os.path.join(folder, n)))
                    and n.lower() != "desktop.ini"), key=str.lower)
    pairs = []
    for i, old in enumerate(files, 1):
        stem, ext = os.path.splitext(old)
        if find:
            stem = stem.replace(find, replace)
        new = prefix + stem + suffix + (f"_{i:03}" if number else "") + ext
        if new == old:
            continue
        if (any(c in '<>:"/\\|?*' or ord(c) < 32 for c in new) or new.endswith((".", " "))
                or not stem + prefix + suffix
                or new.split(".")[0].strip().lower() in RESERVED):
            raise ValueError("Not a valid Windows file name: " + new)
        pairs.append((old, new))
    moving = {old for old, _ in pairs}
    taken = {n.lower() for n in names if n not in moving}
    for _, new in pairs:
        if new.lower() in taken:
            raise ValueError("Two files would have the same name: " + new)
        taken.add(new.lower())
    return pairs

def apply(folder, pairs):
    """Rename in two steps so files can swap names. Roll back if anything fails."""
    path = lambda name: os.path.join(folder, name)
    moving = {old.lower() for old, _ in pairs}
    for old, new in pairs:
        if not os.path.isfile(path(old)):
            raise OSError("File is missing: " + old)
        if new.lower() not in moving and os.path.lexists(path(new)):
            raise OSError("File already exists: " + new)
    temps = [f"~rename-{uuid.uuid4().hex}" for _ in pairs]
    steps = [(old, t) for (old, _), t in zip(pairs, temps)]
    steps += [(t, new) for (_, new), t in zip(pairs, temps)]
    done = []
    try:
        for source, target in steps:
            os.rename(path(source), path(target))
            done.append((source, target))
    except OSError:
        for source, target in reversed(done):
            os.rename(path(target), path(source))
        raise
