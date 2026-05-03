"""Single-instance lock via TCP port binding on localhost:38765.

The port is released automatically when the process exits or crashes — no stale lockfile.
"""

import errno
import socket

LOCK_PORT = 38765


def acquire_lock() -> socket.socket | None:
    """Bind to localhost:LOCK_PORT. Returns socket if acquired, None if already in use."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", LOCK_PORT))
        sock.listen(1)
        return sock
    except OSError as e:
        if e.errno in (errno.EADDRINUSE, 10048):  # 10048 = Windows WSAEADDRINUSE
            return None
        raise


def release_lock(sock: socket.socket | None) -> None:
    if sock:
        try:
            sock.close()
        except OSError:
            pass
