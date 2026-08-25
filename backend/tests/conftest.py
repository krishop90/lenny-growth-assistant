import os
import tempfile

# File-based SQLite so all connections share one schema (in-memory does not).
_dbfile = os.path.join(tempfile.gettempdir(), "lenny_test.db")
if os.path.exists(_dbfile):
    os.remove(_dbfile)
os.environ.setdefault("DATABASE_URL", f"sqlite+pysqlite:///{_dbfile}")
