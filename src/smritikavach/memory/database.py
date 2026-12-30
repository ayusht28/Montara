"""One shared SQLite connection, guarded by a lock, with nestable transactions."""

from __future__ import annotations

import contextlib
import os
import sqlite3
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class DatabaseUnavailable(sqlite3.DatabaseError):
    """The file cannot be opened for writing: it is damaged, read-only or locked."""


class Database:
    """The engine and its audit log share one Database, so a write and its audit entry commit together."""

    def __init__(self, path: str | Path = ":memory:", timeout: float = 5.0) -> None:
        self.path = str(path) if str(path) == ":memory:" else str(Path(path).resolve())
        self._lock = threading.RLock()
        self._depth = 0
        self.cleanup_pending = False  # True while deleted text may still be in the write-ahead file
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.close(os.open(self.path, os.O_CREAT | os.O_RDONLY, 0o600))
            for suffix in ("", "-wal", "-shm"):  # only this user may read the memories
                with contextlib.suppress(OSError):
                    os.chmod(self.path + suffix, os.stat(self.path + suffix).st_mode & 0o700)
        self._connection = sqlite3.connect(
            self.path, check_same_thread=False, isolation_level=None, timeout=timeout
        )
        self._connection.row_factory = sqlite3.Row
        # Damaged text must be shown and reported, not stop the audit check.
        self._connection.text_factory = lambda raw: raw.decode("utf-8", "replace")
        self._connection.create_function("casefold", 1, str.casefold, deterministic=True)
        try:
            self._use_wal(timeout)
            self._connection.execute("PRAGMA secure_delete=ON")
            with self.transaction() as connection:
                # Writes the value it already has, to find a read-only file now and not at the first message.
                version = connection.execute("PRAGMA user_version").fetchone()[0]
                connection.execute(f"PRAGMA user_version = {version}")
        except sqlite3.DatabaseError as error:
            self._connection.close()
            raise DatabaseUnavailable(f"The database {self.path} cannot be opened: {error}") from error
        self.scrub()  # finishes a cleanup that an earlier run could not do

    def _use_wal(self, timeout: float) -> None:
        """SQLite does not wait for a lock here, so several processes starting together need a retry."""
        deadline = time.monotonic() + timeout
        while True:
            try:
                self._connection.execute("PRAGMA journal_mode=WAL")
                return
            except sqlite3.OperationalError as error:
                if "locked" not in str(error) or time.monotonic() > deadline:
                    raise
                time.sleep(0.02)

    @contextmanager
    def transaction(self, write: bool = True) -> Iterator[sqlite3.Connection]:
        """Commit on success and roll everything back on any error.

        With `write=False` it is only a consistent view, which works while another process writes.
        """
        with self._lock:
            outermost = self._depth == 0
            if outermost:
                self._connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            self._depth += 1
            try:
                yield self._connection
                if outermost:
                    self._connection.execute("COMMIT")
            except BaseException:
                # SQLite may already have rolled back, for example when the disk is full.
                if outermost and self._connection.in_transaction:
                    self._connection.execute("ROLLBACK")
                raise
            finally:
                self._depth -= 1
            if outermost and write and self.cleanup_pending:
                self.scrub(wait_ms=0)

    def query(self, sql: str, parameters: tuple | dict = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._connection.execute(sql, parameters).fetchall()

    def scrub(self, wait_ms: int = 200) -> None:
        """After a deletion, also clear the old text from the write-ahead file.

        This is impossible while another program is reading the file. `cleanup_pending` is then True, and
        every later write, the next start and `close` try again.
        """
        with self._lock:
            normal_wait = self._connection.execute("PRAGMA busy_timeout").fetchone()[0]
            self._connection.execute(f"PRAGMA busy_timeout = {wait_ms}")
            try:
                busy = self._connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]
                self.cleanup_pending = bool(busy)
            except sqlite3.Error:
                self.cleanup_pending = True
            finally:
                self._connection.execute(f"PRAGMA busy_timeout = {normal_wait}")

    def close(self) -> None:
        with self._lock:
            if self.cleanup_pending:
                self.scrub()
            self._connection.close()
