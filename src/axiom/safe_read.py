"""Read regular local files without blocking on a leaf-file substitution."""
import os
import stat
from contextlib import contextmanager


@contextmanager
def open_regular(path):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError("expected a regular local artifact file")
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0)
             | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))
    fd = os.open(path, flags)
    try:
        actual = os.fstat(fd)
        current = path.lstat()
        identity = lambda info: (info.st_dev, info.st_ino)
        if (not stat.S_ISREG(actual.st_mode) or not stat.S_ISREG(current.st_mode)
                or identity(before) != identity(actual)
                or identity(current) != identity(actual)):
            raise ValueError("artifact changed during open or is not a regular file")
        with os.fdopen(fd, "rb") as stream:
            fd = None
            yield stream
    finally:
        if fd is not None:
            os.close(fd)
