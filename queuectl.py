#!/usr/bin/env python3
import click
import json
import os
import signal
from queue.db import init_db, enqueue_job, get_status, list_jobs, get_job, move_job_to_pending
from queue.worker import WorkerManager
from queue.config import set_config, get_config

DB_PATH = os.environ.get('QUEUECTL_DB', 'queuectl.db')
PID_FILE = os.environ.get('QUEUECTL_PID', 'queuectl.pid')

@click.group()
def cli():
    """QueueCTL - CLI Background Job Queue System"""
    init_db(DB_PATH)

@cli.command()
@click.argument('job_json')
def enqueue(job_json):
    """Add a job to the queue."""
    job = json.loads(job_json)
    enqueue_job(DB_PATH, job)
    click.echo(f"Enqueued job {job.get('id')}")

@cli.group()
def worker():
    """Manage workers."""
    pass

@worker.command('start')
@click.option('--count', default=1, help='Number of worker threads')
def worker_start(count):
    """Start workers (foreground)."""
    manager = WorkerManager(DB_PATH, count=count, pid_file=PID_FILE)
    manager.run()

@worker.command('stop')
def worker_stop():
    """Stop workers gracefully."""
    if not os.path.exists(PID_FILE):
        click.echo("No PID file found. Is worker running?")
        return
    with open(PID_FILE, "r") as f:
        pid = int(f.read().strip())
    try:
        os.kill(pid, signal.SIGINT)
        click.echo(f"Sent stop signal to worker manager (PID {pid})")
    except Exception as e:
        click.echo(f"Error stopping workers: {e}")

@cli.command()
def status():
    """Show summary of job states."""
    stats = get_status(DB_PATH)
    click.echo("📊 Job Summary:")
    for k, v in stats.items():
        click.echo(f"  {k:>10}: {v}")

@cli.command()
@click.option('--state', default=None, help='Filter by job state')
def list(state):
    """List jobs by state."""
    rows = list_jobs(DB_PATH, state)
    from tabulate import tabulate
    if not rows:
        click.echo("No jobs found.")
        return
    click.echo(tabulate(rows, headers=['id','command','state','attempts','max_retries','available_at']))

@cli.group()
def dlq():
    """Manage Dead Letter Queue."""
    pass

@dlq.command('list')
def dlq_list():
    """List DLQ jobs."""
    from tabulate import tabulate
    rows = list_jobs(DB_PATH, 'dead')
    if not rows:
        click.echo("No jobs in DLQ.")
        return
    click.echo(tabulate(rows, headers=['id','command','state','attempts','max_retries','available_at']))

@dlq.command('retry')
@click.argument('job_id')
def dlq_retry(job_id):
    """Retry a job from DLQ."""
    job = get_job(DB_PATH, job_id)
    if not job:
        click.echo("❌ Job not found.")
        return
    if job["state"] != "dead":
        click.echo("⚠️ Job is not in DLQ.")
        return
    move_job_to_pending(DB_PATH, job_id)
    click.echo(f"♻️  Job {job_id} moved back to pending state.")

@cli.group()
def config():
    """Manage queue configuration."""
    pass

@config.command('set')
@click.argument('key')
@click.argument('value')
def config_set(key, value):
    """Set a config value."""
    set_config(DB_PATH, key, value)
    click.echo(f"⚙️  Set {key} = {value}")

if __name__ == "__main__":
    cli()
