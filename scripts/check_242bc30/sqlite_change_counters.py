"""What do SQLite's change counters report in the situations the ledger cares about? (WAL mode, as the ledger uses.)"""
import sqlite3, tempfile, os, sys
print("sqlite", sqlite3.sqlite_version)
path = os.path.join(tempfile.mkdtemp(), "t.sqlite3")
def connect():
    c = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
    c.execute("PRAGMA journal_mode = WAL"); c.execute("PRAGMA synchronous = FULL")
    return c
a = connect()
a.executescript("CREATE TABLE IF NOT EXISTS e (sequence INTEGER PRIMARY KEY, payload TEXT NOT NULL);"
                "CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON e BEGIN SELECT RAISE(ABORT, 'immutable'); END;")
def marker(c):
    return (c.execute("PRAGMA data_version").fetchone()[0], c.execute("PRAGMA schema_version").fetchone()[0], c.total_changes)
def show(label, before, after):
    names = ("data_version", "schema_version", "total_changes")
    changed = [f"{n} {x}->{y}" for n, x, y in zip(names, before, after) if x != y]
    print(f"{label:62s} {', '.join(changed) if changed else 'nothing changed'}")
m = marker(a)
a.execute("BEGIN IMMEDIATE"); a.execute("INSERT INTO e VALUES (1, 'x')"); a.execute("COMMIT"); n = marker(a); show("own insert and commit", m, n); m = n
for i in range(2, 3000): a.execute("INSERT INTO e VALUES (?, ?)", (i, "y" * 2000))
n = marker(a); show("own 2,998 inserts (several automatic checkpoints)", m, n); m = n
a.execute("SELECT count(*) FROM e").fetchone(); n = marker(a); show("own read", m, n); m = n
b = connect(); b.execute("INSERT INTO e VALUES (100000, 'other')"); n = marker(a); show("another connection inserts and commits", m, n); m = n
b.execute("DROP TRIGGER no_update"); n = marker(a); show("another connection drops the trigger", m, n); m = n
b.execute("UPDATE e SET payload = 'changed' WHERE sequence = 1"); n = marker(a); show("another connection updates a row", m, n); m = n
b.execute("PRAGMA wal_checkpoint(TRUNCATE)"); n = marker(a); show("another connection checkpoints, no data change", m, n); m = n
b.close()
a.execute("SELECT count(*) FROM sqlite_master").fetchone(); a.execute("CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON e BEGIN SELECT RAISE(ABORT, 'immutable'); END;"); n = marker(a); show("own create trigger", m, n); m = n
a.execute("DROP TRIGGER no_update"); n = marker(a); show("own drop trigger", m, n); m = n
a.execute("UPDATE e SET payload = 'again' WHERE sequence = 2"); n = marker(a); show("own update of a row", m, n); m = n
a.execute("DELETE FROM e WHERE sequence = 3"); n = marker(a); show("own delete of a row", m, n); m = n
c = sqlite3.connect(path); c.execute("DELETE FROM e WHERE sequence = 4"); c.commit(); c.close(); n = marker(a); show("a short-lived connection deletes a row and closes", m, n); m = n
a.close()
mem = sqlite3.connect(":memory:", isolation_level=None); mem.execute("CREATE TABLE e (sequence INTEGER PRIMARY KEY, payload TEXT)")
m = marker(mem); mem.execute("INSERT INTO e VALUES (1, 'x')"); n = marker(mem); show("in-memory database: own insert", m, n)
