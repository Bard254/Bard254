"""SQLite-backed job leases, fencing and idempotent simulated side effects."""
from contextlib import contextmanager
from dataclasses import dataclass
import json
import sqlite3
from pathlib import Path


class Conflict(ValueError):
    """An idempotency key was reused with different input."""


class StaleLease(RuntimeError):
    """A worker no longer owns this job."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


@contextmanager
def transaction(path):
    conn = sqlite3.connect(path, isolation_level=None, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=10000")
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


@dataclass(frozen=True)
class Lease:
    job_id: str
    payload: dict
    fence: int
    expires_at: int


class JobStore:
    def __init__(self, path):
        self.path = Path(path)
        with transaction(self.path) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('pending','leased','done')),
                fence INTEGER NOT NULL DEFAULT 0 CHECK(fence >= 0),
                available_at INTEGER NOT NULL, lease_until INTEGER,
                result TEXT,
                CHECK ((state = 'leased') = (lease_until IS NOT NULL)),
                CHECK ((state = 'done') = (result IS NOT NULL))
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS job_ready ON jobs(state, available_at, lease_until, id)")

    def submit(self, job_id, payload, now=0):
        if not isinstance(job_id, str) or not job_id.strip() or not isinstance(payload, dict):
            raise ValueError("Expected a nonempty job ID and JSON object")
        encoded = canonical(payload)
        with transaction(self.path) as db:
            row = db.execute("SELECT payload FROM jobs WHERE id=?", (job_id,)).fetchone()
            if row:
                if row['payload'] != encoded:
                    raise Conflict(job_id)
                return False
            db.execute("INSERT INTO jobs(id,payload,state,available_at) VALUES(?,?,'pending',?)",
                       (job_id, encoded, now))
            return True

    def claim(self, now, ttl=10):
        if not isinstance(ttl, int) or ttl <= 0:
            raise ValueError("Lease TTL must be positive")
        with transaction(self.path) as db:
            row = db.execute("""SELECT id,payload,fence FROM jobs
                WHERE (state='pending' AND available_at<=?)
                   OR (state='leased' AND lease_until<=?)
                ORDER BY available_at,id LIMIT 1""", (now, now)).fetchone()
            if row is None:
                return None
            fence = row['fence'] + 1
            db.execute("UPDATE jobs SET state='leased',fence=?,lease_until=? WHERE id=?",
                       (fence, now + ttl, row['id']))
            return Lease(row['id'], json.loads(row['payload']), fence, now + ttl)

    def _transition(self, lease, now, sql, args):
        with transaction(self.path) as db:
            changed = db.execute(sql + " WHERE id=? AND state='leased' AND fence=? AND lease_until>?",
                                 (*args, lease.job_id, lease.fence, now)).rowcount
            if changed != 1:
                raise StaleLease(lease.job_id)

    def complete(self, lease, result, now):
        self._transition(lease, now, "UPDATE jobs SET state='done',result=?,lease_until=NULL",
                         (canonical(result),))

    def retry(self, lease, now, delay=1):
        if not isinstance(delay, int) or delay < 0:
            raise ValueError("Retry delay must be nonnegative")
        self._transition(lease, now, "UPDATE jobs SET state='pending',available_at=?,lease_until=NULL",
                         (now + delay,))

    def get(self, job_id):
        with transaction(self.path) as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            return dict(row) if row else None


class SimulatedProvider:
    """An independent durable side-effect ledger; never contacts external services."""
    def __init__(self, path):
        self.path = Path(path)
        with transaction(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS effects (key TEXT PRIMARY KEY, payload TEXT NOT NULL, result TEXT NOT NULL)")

    def execute(self, key, payload, timeout_after_commit=False):
        encoded = canonical(payload)
        with transaction(self.path) as db:
            row = db.execute("SELECT payload,result FROM effects WHERE key=?", (key,)).fetchone()
            if row:
                if row['payload'] != encoded:
                    raise Conflict(key)
                result = json.loads(row['result'])
            else:
                result = {'effect_id': key, 'status': 'accepted'}
                db.execute("INSERT INTO effects VALUES(?,?,?)", (key, encoded, canonical(result)))
        if timeout_after_commit:
            raise TimeoutError("Injected response loss after durable commit")
        return result

    def effect_count(self):
        with transaction(self.path) as db:
            return db.execute("SELECT count(*) FROM effects").fetchone()[0]


def run_worker(store, provider, now, ttl=10, timeout=False, key_for=None):
    """One deterministic worker iteration. Retries preserve logical identity."""
    lease = store.claim(now, ttl)
    if lease is None:
        return 'idle'
    key = key_for(lease) if key_for else lease.job_id
    try:
        result = provider.execute(key, lease.payload, timeout_after_commit=timeout)
    except TimeoutError:
        store.retry(lease, now, delay=1)
        return 'retry'
    store.complete(lease, result, now)
    return 'done'
