"""
Utility helpers for path normalization, binary detection, and deterministic traversal.
"""

import os


def normalize_posix(rel_path):
    """
    Normalize a relative path to POSIX style with forward slashes.
    """
    return rel_path.replace("\\", "/")


def is_binary_bytes(head):
    """
    Heuristic binary detection from a byte prefix.
    Returns True if the data likely represents a binary file.
    """
    if not head:
        return False
    if b"\x00" in head:
        return True
    printable = set(range(32, 127))
    printable.update({7, 8, 9, 10, 12, 13, 27})
    total = len(head)
    nontext = 0
    for b in head:
        if b not in printable:
            nontext += 1
    return bool(total and (nontext / float(total) > 0.30))


def iter_files_deterministic(root):
    """
    Yield (rel_path_posix, abs_path) pairs for all files under root, sorted deterministically.
    Symlinks are not followed.
    """
    entries = []
    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        dirnames.sort()
        filenames.sort()
        for fname in filenames:
            abs_path = os.path.join(dirpath, fname)
            rel_path = os.path.relpath(abs_path, root)
            rel_posix = normalize_posix(rel_path)
            entries.append((rel_posix, abs_path))
    entries.sort(key=lambda t: t[0])
    for item in entries:
        yield item
