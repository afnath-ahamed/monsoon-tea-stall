"""Give a single game process exclusive access to a player profile."""

from contextlib import contextmanager
import errno
import os
from time import monotonic, sleep

if os.name == "nt":
    import msvcrt
else:
    import fcntl


class ProfileInUse(Exception):
    """Another game process owns the profile lock."""


@contextmanager
def lock_profile(preferences_path):
    path = preferences_path.with_name("cafe-session.lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Keep the file in place so every process locks the same file. The OS
    # releases the lock when the handle closes, including after a forced exit.
    with path.open("a+b") as file:
        deadline = monotonic() + (0.15 if os.name == "nt" else 0)
        while True:
            file.seek(0)
            try:
                if os.name == "nt":
                    msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                if error.errno not in (errno.EACCES, errno.EAGAIN):
                    raise
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise ProfileInUse from error
                # Windows may finish releasing byte locks just after a process exits.
                sleep(min(0.01, remaining))
            else:
                break
        yield
