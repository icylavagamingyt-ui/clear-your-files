"""Storage analysis and empty folder detection."""
import os, stat
from collections import defaultdict
from . import cleaner

TYPES = {
    "Pictures": "jpg jpeg png gif bmp webp heic svg raw",
    "Videos": "mp4 mkv avi mov wmv webm",
    "Music": "mp3 wav flac aac m4a ogg",
    "Documents": "pdf doc docx xls xlsx ppt pptx txt md csv",
    "Archives": "zip rar 7z tar gz iso",
    "Programs": "exe msi bat dll",
}
CATEGORY = {"." + ext: name for name, exts in TYPES.items() for ext in exts.split()}

def check_root(root):
    if cleaner.is_protected(root):
        raise ValueError("That is a system or app folder. Choose a personal folder.")
    return os.path.abspath(root)

def analyze(root):
    """Return (folders, types) as [(name, bytes)] lists, largest first."""
    root = check_root(root)
    folders, types = defaultdict(int), defaultdict(int)
    for path, st in cleaner.walk(root):
        parts = os.path.relpath(path, root).split(os.sep)
        folders[parts[0] if len(parts) > 1 else "(files directly in this folder)"] += st.st_size
        types[CATEGORY.get(os.path.splitext(path)[1].lower(), "Other")] += st.st_size
    order = lambda d: sorted(d.items(), key=lambda item: item[1], reverse=True)
    return order(folders), order(types)

def _scan(folder):
    """Return (is_empty, outermost empty folders found inside a non-empty one)."""
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return False, []
    empty, inside, children = True, [], []
    for e in entries:
        try:
            st = os.lstat(e.path)
        except OSError:
            empty = False
            continue
        if (stat.S_ISDIR(st.st_mode) and not cleaner.is_link(st)
                and e.name.lower() not in cleaner.SKIP):
            child_empty, found = _scan(e.path)
            inside += found
            if child_empty:
                children.append(e.path)
            else:
                empty = False
        else:
            empty = False
    return empty, [] if empty else inside + children

def find_empty(root):
    root = check_root(root)
    empty, found = _scan(root)
    if empty:  # never offer the chosen folder itself
        found = [e.path for e in os.scandir(root)]
    return sorted(found)

def remove_empty(path):
    """Recycle a folder only if it still contains no files."""
    if not _scan(path)[0]:
        raise OSError("Folder is no longer empty")
    cleaner.recycle(path)
