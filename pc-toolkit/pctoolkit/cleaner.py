"""Scanning and deletion logic (no GUI code here)."""
import ctypes, hashlib, os, stat, time
from collections import defaultdict
from ctypes import wintypes

SKIP = {"windows", "program files", "program files (x86)", "programdata",
        "appdata", "$recycle.bin", "system volume information", ".git", "node_modules"}

def is_link(st):
    """True for symlinks, junctions and other reparse points."""
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)

def is_protected(path):
    return any(p.lower() in SKIP for p in os.path.abspath(path).split(os.sep))

def walk(root):
    """Yield (path, stat) for regular files, never following links."""
    stack = [root]
    while stack:
        try:
            entries = list(os.scandir(stack.pop()))
        except OSError:
            continue
        for e in entries:
            try:
                st = os.lstat(e.path)
            except OSError:
                continue
            if is_link(st):
                continue
            if stat.S_ISDIR(st.st_mode):
                if e.name.lower() not in SKIP:
                    stack.append(e.path)
            elif stat.S_ISREG(st.st_mode):
                yield e.path, st

def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()

def find_duplicates(root):
    """Return [(size, [paths])]. The first path is the oldest copy."""
    if is_protected(root):
        raise ValueError("That is a system or app folder. Choose a personal folder.")
    by_size, seen = defaultdict(list), set()
    for path, st in walk(os.path.abspath(root)):
        key = (st.st_dev, st.st_ino)
        if st.st_size == 0 or (st.st_ino and key in seen):  # empty or hard link
            continue
        seen.add(key)
        by_size[st.st_size].append((st.st_mtime, len(path), path))
    groups = []
    for size, files in by_size.items():
        if len(files) < 2:
            continue
        by_hash = defaultdict(list)
        for *_, path in sorted(files):
            try:
                by_hash[digest(path)].append(path)
            except OSError:
                pass
        groups += [(size, p) for p in by_hash.values() if len(p) > 1]
    return sorted(groups, key=lambda g: g[0] * (len(g[1]) - 1), reverse=True)

def find_large(root, min_mb=100):
    """Return [(path, size)] of files at least min_mb, largest first."""
    if is_protected(root):
        raise ValueError("That is a system or app folder. Choose a personal folder.")
    limit = min_mb * 1024 * 1024
    found = [(p, st.st_size) for p, st in walk(os.path.abspath(root)) if st.st_size >= limit]
    return sorted(found, key=lambda f: f[1], reverse=True)

def temp_folders():
    found = [os.environ.get("TEMP", "")]
    if os.environ.get("SystemRoot"):
        found.append(os.path.join(os.environ["SystemRoot"], "Temp"))
    # Guard against a TEMP variable that points somewhere important
    return [f for f in found
            if os.path.basename(os.path.normpath(f)).lower() in ("temp", "tmp")
            and os.path.isdir(f)]

def find_temp(min_age_hours=24):
    cutoff = time.time() - min_age_hours * 3600
    return [(p, st.st_size) for folder in temp_folders() for p, st in walk(folder)
            if max(st.st_mtime, st.st_ctime) < cutoff]

class _FileOp(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                ("pFrom", ctypes.c_void_p), ("pTo", ctypes.c_void_p),
                ("fFlags", wintypes.WORD), ("aborted", wintypes.BOOL),
                ("mappings", ctypes.c_void_p), ("title", wintypes.LPCWSTR)]

def recycle(path):
    """Move to the Recycle Bin. Windows warns first if it can only delete permanently."""
    buf = ctypes.create_unicode_buffer(os.path.abspath(path) + "\0")
    op = _FileOp(wFunc=3, pFrom=ctypes.addressof(buf), fFlags=0x4054)
    if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) or op.aborted:
        raise OSError("Could not recycle " + path)

def remove_duplicates(keep, remove):
    """Recycle copies only if they still match the file being kept."""
    done, failed = 0, 0
    original = digest(keep)
    for path in remove:
        try:
            if os.path.samefile(keep, path) or digest(path) != original:
                raise OSError("File changed since the scan")
            recycle(path)
            done += 1
        except OSError:
            failed += 1
    return done, failed

def delete_temp(files):
    """Permanently delete temp files. Files in use are skipped."""
    done, failed = 0, 0
    for path, _ in files:
        try:
            os.remove(path)
            done += 1
        except OSError:
            failed += 1
    return done, failed
