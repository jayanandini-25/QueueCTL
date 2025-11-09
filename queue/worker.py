import threading
import time
import os
import signal
import uuid
from .db import claim_job, complete_job, fail_job, get_config
from .executor import run_command


class Worker:
    def __init__(self, db_path, worker_id, stop_event):
        self.db_path = db_path
        self.worker_id = worker_id
        self.stop_event = stop_event
        self.backoff_base = int(get_config(db_path, "backoff_base") or 2)

    def run(self):
        while not self.stop_event.is_set():
            job = claim_job(self.db_path, self.worker_id)
            if not job:
                time.sleep(1)
                continue

            job_id = job["id"]
            cmd = job["command"]

            print(f"[Worker {self.worker_id}] Executing job {job_id}: {cmd}")
            code, output = run_command(cmd)
            print(f"[Worker {self.worker_id}] Exit code: {code}")

            if code == 0:
                print(f"[Worker {self.worker_id}] Job {job_id} completed successfully\n")
                complete_job(self.db_path, job_id, output)
            else:
                print(f"[Worker {self.worker_id}] Job {job_id} failed. Retrying if allowed.\n")
                fail_job(self.db_path, job_id, output, self.backoff_base)

            time.sleep(0.1)


class WorkerManager:
    def __init__(self, db_path, count=1, pid_file="queuectl.pid"):
        self.db_path = db_path
        self.count = count
        self.pid_file = pid_file
        self.stop_event = threading.Event()

    def _write_pid(self):
        with open(self.pid_file, "w") as f:
            f.write(str(os.getpid()))

    def _remove_pid(self):
        if os.path.exists(self.pid_file):
            os.remove(self.pid_file)

    def _handle_signal(self, sig, frame):
        print("Stopping workers gracefully...")
        self.stop_event.set()

    def run(self):
        self._write_pid()
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)

        try:
            threads = []
            for i in range(self.count):
                worker_id = f"worker-{i}-{uuid.uuid4().hex[:5]}"
                worker = Worker(self.db_path, worker_id, self.stop_event)
                t = threading.Thread(target=worker.run, daemon=True)
                t.start()
                threads.append(t)
                print(f"Started worker thread {worker_id}")

            print(f"Worker manager running with {self.count} worker(s). PID={os.getpid()}")

            while not self.stop_event.is_set():
                time.sleep(0.5)

        finally:
            self._remove_pid()
            print("All workers stopped.")
