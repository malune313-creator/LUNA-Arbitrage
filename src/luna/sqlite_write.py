"""Transaction ownership shared by the paper SQLite stores."""
from contextlib import contextmanager


@contextmanager
def write_transaction(connect, db=None):
    if db is not None:
        if not db.in_transaction:
            raise ValueError("the supplied SQLite connection must own an active transaction")
        yield db
        return

    with connect() as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        yield connection
