"""Demonstration script for QueueCTL."""
import subprocess
import time
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent
CLI = str(ROOT / "queuectl.py")

jobs = [
    {"id":"job_ok","command":"echo OK","max_retries":2},
    {"id":"job_fail","command":"python -c \"import sys; sys.exit(2)\"","max_retries":2},
    {"id":"job_slow","command":"timeout /T 2 && echo DONE","max_retries":1}
]

for j in jobs:
    subprocess.run(["python", CLI, "enqueue", json.dumps(j)])

p = subprocess.Popen(["python", CLI, "worker", "start", "--count","2"])
print("Workers running for 10 seconds...")
time.sleep(10)
p.terminate()
p.wait()
print("Workers stopped.\n")

subprocess.run(["python", CLI, "status"])
subprocess.run(["python", CLI, "dlq", "list"])
