import sqlite3
from datetime import datetime, timezone, timedelta
import uuid

SCHEMA = '''
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  command TEXT NOT NULL,
  state TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  max_retries INTEGER NOT NULL DEFAULT 3,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  available_at TEXT NOT NULL,
  output TEXT,
  locked_by TEXT
);

CREATE TABLE IF NOT EXISTS config (
  key TEXT PRIMARY KEY,
  value TEXT
);
'''

def now_iso():
    return datetime.now(timezone.utc).isoformat()

def init_db(db_path='queuectl.db'):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.executescript(SCHEMA)
    cur.execute("INSERT OR IGNORE INTO config(key,value) VALUES('backoff_base','2')")
    cur.execute("INSERT OR IGNORE INTO config(key,value) VALUES('max_retries','3')")
    conn.commit()
    conn.close()

def enqueue_job(db_path, job_dict):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    job_id = job_dict.get("id") or str(uuid.uuid4())
    cmd = job_dict.get("command")
    maxr = job_dict.get("max_retries", 3)
    t = now_iso()
    cur.execute('''INSERT OR REPLACE INTO jobs(id,command,state,attempts,max_retries,created_at,updated_at,available_at)
                   VALUES(?,?,?,?,?,?,?,?)''',
                (job_id, cmd, "pending", 0, maxr, t, t, t))
    conn.commit()
    conn.close()

def _row_to_job(r):
    return {
        'id': r[0], 'command': r[1], 'state': r[2],
        'attempts': r[3], 'max_retries': r[4],
        'created_at': r[5], 'updated_at': r[6],
        'available_at': r[7], 'output': r[8], 'locked_by': r[9]
    }

def claim_job(db_path, worker_id):
    conn = sqlite3.connect(db_path)
    conn.isolation_level = None
    cur = conn.cursor()
    cur.execute("BEGIN IMMEDIATE")
    now = now_iso()
    cur.execute("SELECT id FROM jobs WHERE state='pending' AND available_at<=? ORDER BY created_at LIMIT 1", (now,))
    row = cur.fetchone()
    if not row:
        conn.commit()
        conn.close()
        return None
    job_id = row[0]
    cur.execute("UPDATE jobs SET state='processing', attempts=attempts+1, locked_by=?, updated_at=? WHERE id=?",
                (worker_id, now, job_id))
    conn.commit()
    cur.execute("SELECT * FROM jobs WHERE id=?", (job_id,))
    job = cur.fetchone()
    conn.close()
    return _row_to_job(job)

def complete_job(db_path, job_id, output):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("UPDATE jobs SET state='completed', output=?, updated_at=? WHERE id=?",
                (output, now_iso(), job_id))
    conn.commit()
    conn.close()

def fail_job(db_path, job_id, output, backoff_base):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT attempts, max_retries FROM jobs WHERE id=?", (job_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        return
    attempts, maxr = row
    t = now_iso()
    if attempts >= maxr:
        cur.execute("UPDATE jobs SET state='dead', output=?, updated_at=? WHERE id=?",
                    (output, t, job_id))
    else:
        delay = backoff_base ** attempts
        available_at = (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat()
        cur.execute("UPDATE jobs SET state='pending', output=?, available_at=?, updated_at=? WHERE id=?",
                    (output, available_at, t, job_id))
    conn.commit()
    conn.close()

def get_status(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    states = ['pending','processing','completed','dead']
    result = {}
    for s in states:
        cur.execute("SELECT COUNT(1) FROM jobs WHERE state=?", (s,))
        result[s] = cur.fetchone()[0]
    conn.close()
    return result

def list_jobs(db_path, state=None):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    if state:
        cur.execute("SELECT id,command,state,attempts,max_retries,available_at FROM jobs WHERE state=?", (state,))
    else:
        cur.execute("SELECT id,command,state,attempts,max_retries,available_at FROM jobs")
    data = cur.fetchall()
    conn.close()
    return data

def get_job(db_path, job_id):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT * FROM jobs WHERE id=?", (job_id,))
    r = cur.fetchone()
    conn.close()
    return _row_to_job(r) if r else None

def move_job_to_pending(db_path, job_id):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    t = now_iso()
    cur.execute("UPDATE jobs SET state='pending', attempts=0, available_at=?, updated_at=? WHERE id=?",
                (t, t, job_id))
    conn.commit()
    conn.close()

def get_config(db_path, key, default=None):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT value FROM config WHERE key=?", (key,))
    r = cur.fetchone()
    conn.close()
    return r[0] if r else default

def set_config_db(db_path, key, value):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("INSERT OR REPLACE INTO config(key,value) VALUES(?,?)", (key, str(value)))
    conn.commit()
    conn.close()
