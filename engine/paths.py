"""Filesystem checks for the host and isolated worker. Anchors are canonical catalog roots."""

import os
import stat
from contextlib import contextmanager
from pathlib import Path

_INVALID = "Missing or unsafe local file. Check the model directory and its links."


def checked(root, path, *, directory=False):
    """Allow internal aliases, but never reinterpret the trusted root after selection."""
    if not root.is_absolute() or not path.is_relative_to(root) or ".." in path.parts:
        raise ValueError(_INVALID)
    try:
        target = path.resolve(strict=True)
        if target == root or not target.is_relative_to(root):
            raise ValueError(_INVALID)
        correct_type = target.is_dir() if directory else target.is_file()
    except (OSError, RuntimeError, ValueError):
        raise ValueError(_INVALID) from None
    if not correct_type:
        raise ValueError(_INVALID)
    return target


def check_tree(folder):
    """Check the selected bundle, including optional files that only mflux opens."""
    root = folder.parent
    seen = set()

    def visit(directory, ancestors):
        if directory in ancestors:
            raise ValueError(_INVALID)
        if directory in seen:
            return
        seen.add(directory)
        with os.scandir(directory) as entries:
            for entry in entries:
                if entry.is_symlink():
                    target = checked(root, Path(entry.path), directory=entry.is_dir())
                    if target.is_dir():
                        visit(target, ancestors | {directory})
                elif entry.is_dir(follow_symlinks=False):
                    visit(Path(entry.path), ancestors | {directory})
                elif not entry.is_file(follow_symlinks=False):
                    raise ValueError(_INVALID)

    try:
        visit(checked(root, folder, directory=True), set())
    except (OSError, RecursionError):
        raise ValueError(_INVALID) from None


def _open_fd(path):
    flags = os.O_RDONLY | os.O_NONBLOCK
    if nofollow := getattr(os, "O_NOFOLLOW_ANY", 0):  # macOS checks all components in one operation.
        return os.open(path, flags | nofollow)
    # POSIX fallback for offline checks on hosts without O_NOFOLLOW_ANY.
    directory = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open(path.anchor, directory)
    try:
        for name in path.parts[1:-1]:
            child = os.open(name, directory, dir_fd=parent)
            os.close(parent)
            parent = child
        return os.open(path.name, flags | os.O_NOFOLLOW, dir_fd=parent)
    finally:
        os.close(parent)


@contextmanager
def open_regular(path):
    """Open a checked absolute target without following a newly substituted link."""
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError(_INVALID)
    try:
        fd = _open_fd(path)
    except OSError:
        raise ValueError(_INVALID) from None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(_INVALID)
        with os.fdopen(fd, "rb", closefd=False) as stream:
            yield stream
    finally:
        os.close(fd)
